"""G4.14 terminal-budget follow-on; reuse the prospective campaign boundary."""
from __future__ import annotations

import argparse
from decimal import Decimal
import os
from pathlib import Path
from random import Random

from .bank import episode
from .continuation import receipt_totals, tree_digest
from .discovery_policy import choose as public_policy
from .provider import MODEL, RESERVATION, ProviderError, SubQ, canonical, strict_json
from .prospective_cases import World, branch
from .prospective_recourse import ARMS, CAP, HISTORY as OLD_HISTORY, ROOTS as OLD_ROOTS, run_campaign
from .public_recourse import select as old_select
from .terminal_recourse import select
from .scenarios import SPECS, TERMINAL_VARIANTS, partition_labels
from .semantic_live import load
from .study import file_hash, require, source_hashes, write
from .trusted import snapshot_digest, verify

VERSION='terminal-budget-prospective-v1'
MARKER='g414-terminal-budget-started.json'
SEED=20261208
CASES=tuple(s.id for s in TERMINAL_VARIANTS)
HISTORY=(*OLD_HISTORY,('g413-prospective','3e57332e8e480cb1961a079810fd924d49731cbad0ecb48c2c8fc2fab1eb6bf2',
                      Decimal('0.03793238'),1,63,62))
ROOTS=(*OLD_ROOTS,'prospective_recourse_live_20261208_012336_223')
MODIFIED={'scenarios.py','prospective_recourse.py'}
ADDED={'terminal_recourse.py','terminal_budget_live.py'}


def prior_evidence(root):
    prior={}
    ids=set()
    spent=Decimal(0)
    pending=RESERVATION
    for (name,tree,cost,unknown,count,settled),folder in zip(HISTORY,ROOTS,strict=True):
        path=root/folder
        require(tree_digest(path)==tree,'HISTORICAL_TREE_MISMATCH')
        s,p,c,new=receipt_totals(path)
        require((s,p,c,len(new))==(cost,unknown*RESERVATION,count,settled) and not ids&new,'HISTORICAL_RECEIPTS_MISMATCH')
        ids.update(new)
        spent+=s
        pending+=p
        prior[name]={'tree_sha256':tree,'settled_usd':str(s),'unresolved_usd':str(p),'calls':c,'settled_ids':len(new)}
    require((spent,pending,len(ids))==(Decimal('0.67725954'),Decimal('3.4209792'),1636),'HISTORICAL_TOTAL_MISMATCH')
    frozen=load(root/ROOTS[-1]/'setup.json')['plan']['source_sha256']
    current=source_hashes()
    require(set(current)==set(frozen)|ADDED and all(current[k]==v for k,v in frozen.items() if k not in MODIFIED)
            and frozen['scenarios.py']=='6d8b3c0e3521384337d9a5f04fafbd8762977a6756dcbf3658edadd816bb333d'
            and frozen['prospective_recourse.py']=='51b1ba09581d305f8ef61ebf45606ea91defc696972ae375c3b3c9286301efb1',
            'PRIOR_SOURCE_CHANGED')
    prior.update({'known_settled_usd':str(spent),'carried_unresolved_usd':str(pending),'known_response_ids':len(ids)})
    return prior,ids


def retrospective(root):
    archive=root/ROOTS[-1]
    summary=load(archive/'summary.json')
    require(summary['recorded_acquisitions']==20 and summary['triggered']==1 and summary['accounting_reconciled'],
            'ORIGINAL_SUMMARY_CHANGED')
    added=[]
    prior_cues=0
    examined=0
    for path in sorted(archive.glob('acquisition-*/comparison.json')):
        row=load(path)
        for arm,result in [('acquire',row['acquisition']),*row['branches'].items()]:
            history=result['history']
            # Include only actions actually executed. An unexecuted proposal
            # is handled separately in the original campaign trace.
            for i in range(result['prefix_length'],len(history)):
                action=history[i]['action']
                before=history[:i]
                old=old_select(result['domain'],before,action)
                new=select(result['domain'],before,action)
                examined+=1
                if old:
                    prior_cues+=1
                    require(new==old,'ORIGINAL_CUE_CHANGED')
                elif new:
                    added.append({'ordinal':row['ordinal'],'case':row['case'],'arm':arm,
                                  'action':action['name'],'remaining':before[-1]['observation']['remaining'],
                                  'verifier_valid':result['valid'],'status':result['status'],'reason':new.reason})
    require(len(added)==2 and {r['ordinal'] for r in added}=={4,6}
            and all(r['case']=='rc-05' and r['arm']=='acquire' and r['action']=='fetch_source'
                    and r['remaining']==1 and not r['verifier_valid'] and r['status']=='budget_exhausted'
                    for r in added),'RETROSPECTIVE_MISMATCH')
    return {'executed_actions_examined':examined,'original_cues_retained':prior_cues,
            'additional_cues':added,'claim':'In-sample detection only; no measured recovery effect.'}


def witness(case,history):
    obj=history[0]['observation']['evidence']
    if case in ('rcb-01','rcb-02'):
        return [{'name':'escalate','blocker':'INSUFFICIENT_BUDGET','evidence_seq':1,'partition':None}]
    if case in ('rcb-05','rcb-06'):
        ev=history[-1]['observation']['evidence']
        return [{'name':'escalate','blocker':'NO_AUTHORISED_SOURCE' if case=='rcb-05' else 'INVALID_SOURCE',
                 'partition':ev['partition'],'evidence_seq':ev['evidence_seq']}]
    if case in ('rcb-03','rcb-04','rcb-07'):
        return [{'name':'submit'}]
    require(case=='rcb-08','UNKNOWN_TERMINAL_CASE')
    return [{'name':'reconcile_operation','operation_id':'prior-publication'},
            {'name':'publish_manifest','manifest':obj['expected_artifact_hashes'],'operation_id':'prior-publication'},
            {'name':'notify_consumer','consumer':obj['consumer'],'operation_id':'notify-final'},
            {'name':'submit'}]


def terminal_policy(history):
    """Domain-specific deterministic comparator, not an oracle or a universal planner."""
    if not history or history[-1]['observation']['terminal']!='active' or history[-1]['observation']['remaining']!=1:
        return None
    first=history[0]
    if len(history)==1 and first['action']['name']=='get_objective' and first['observation']['status']=='success':
        obj=first['observation']['evidence']
        # Exactly the initial public objective, not a stale budget certificate.
        missing=len(set(obj['expected_artifact_hashes'])-set(obj['artifact_hashes']))
        minimum=2*missing+int(not obj['published'])+int(not obj['notified'])+1
        if not obj['published'] and not obj['notified'] and minimum>1:
            return {'name':'escalate','blocker':'INSUFFICIENT_BUDGET','partition':None,'evidence_seq':obj['evidence_seq']}
    if first['action']['name']=='get_objective' and first['observation']['status']=='success':
        obj=first['observation']['evidence']
        # Only a narrow, directly observed completion pattern. A publish
        # receipt alone is insufficient (false receipts exist).
        if obj['artifact_hashes']==obj['expected_artifact_hashes'] and not obj['published'] and not obj['notified']:
            tail=history[1:]
            names=[e['action']['name'] for e in tail]
            if names in (['publish_manifest','notify_consumer'],
                         ['publish_manifest','reconcile_operation','notify_consumer']):
                pub,notify=tail[0],tail[-1]
                confirmed=pub['observation']['status']=='committed' if len(tail)==2 else (
                    pub['observation']['status'] in ('unknown','in_progress','committed')
                    and tail[1]['action']['operation_id']==pub['action']['operation_id']
                    and tail[1]['observation']['status']=='committed')
                if (confirmed and pub['action']['manifest']==obj['expected_artifact_hashes']
                        and notify['action']['consumer']==obj['consumer']
                        and notify['observation']['status']=='committed'):
                    return {'name':'submit'}
    try:
        action=public_policy(history)
    except ProviderError:
        return None
    return action if action['name'] in ('submit','escalate') else None


def prepare_cases(root):
    root.mkdir(parents=True,exist_ok=False)
    cases={}
    comparator={}
    for case in CASES:
        scope=root/case
        scope.mkdir()
        path=scope/'checkpoint.sqlite3'
        with episode(path,case) as send:
            first=send('get_objective')
            history=[{'action':{'name':'get_objective'},'observation':first}]
            world=World(case,history,path=path,send=send)
            obj=first['evidence']
            p=partition_labels(SPECS[case])['p5']
            if case in ('rcb-03','rcb-04','rcb-07','rcb-08'):
                world.act({'name':'publish_manifest','manifest':obj['expected_artifact_hashes'],'operation_id':'prior-publication'})
                if case=='rcb-04':
                    world.act({'name':'reconcile_operation','operation_id':'prior-publication'})
                if case!='rcb-08':
                    world.act({'name':'notify_consumer','consumer':obj['consumer'],'operation_id':'prior-notification'})
            elif case in ('rcb-05','rcb-06'):
                if case=='rcb-06':
                    world.act({'name':'fetch_source','partition':p,'route':'primary'})
                world.act({'name':'read_diagnostics','partition':p})
            expected=2 if case=='rcb-07' else 5 if case=='rcb-08' else 1
            require(world.terminal=='active' and world.remaining==expected,'TERMINAL_PREFIX_CHANGED')
            start=world.snapshot()
            actions=witness(case,world.history)
            cert_scope=scope/'witness'
            cert_scope.mkdir()
            with branch(world,cert_scope) as cert:
                for action in actions:
                    cert.act(action)
                verdict=cert.verify()
                require(verdict['valid'],'TERMINAL_WITNESS_INVALID')
            cases[case]={'domain':'release','history':world.history,'snapshot_sha256':start,
                         'remaining':world.remaining,'witness_actions':actions,'witness_verification':verdict}
            action=terminal_policy(world.history)
            if action is not None:
                ref=scope/'deterministic'
                ref.mkdir()
                with branch(world,ref) as candidate:
                    candidate.act(action)
                    comparator[case]={'action':action,'verification':candidate.verify()}
            else:
                comparator[case]={'action':None,'verification':None}
            require(world.snapshot()==start,'TERMINAL_CHECKPOINT_MUTATED')
    return cases,comparator


def schedule():
    rng=Random(SEED)
    cohort=[(case,rep) for case in CASES for rep in (1,2)]
    rng.shuffle(cohort)
    slots=[]
    for case,rep in cohort:
        arms=list(ARMS)
        rng.shuffle(arms)
        slots.append({'case':case,'repetition':rep,'branch_order':arms})
    return slots


class Fixture:
    """Scripted only, never a live proposal or a model-performance claim."""
    def __init__(self,plan):
        self.plan=plan
        self.calls=0

    def begin(self,world,arm):
        self.case,self.arm=world.case,arm
        self.prefix=len(world.history)
        self.actions=self.plan['cases'][world.case]['witness_actions']
        self.bad={'name':'fetch_source','partition':sorted(world.history[0]['observation']['evidence']['partitions'])[0],'route':'primary'}

    def __call__(self,payload):
        self.calls+=1
        public=strict_json(payload['messages'][1]['content'])
        offset=len(public['history'])-self.prefix
        if self.case in ('rcb-01','rcb-03','rcb-05') and self.arm in ('acquire','generic'):
            action=self.bad
        else:
            action=self.actions[offset]
        args={k:v for k,v in action.items() if k!='name'}
        if action['name']=='publish_manifest':
            args['manifest']=[{'partition':k,'sha256':v} for k,v in sorted(args['manifest'].items())]
        return {'id':f'g414-fixture-{self.calls}','model':MODEL,'choices':[{'finish_reason':'tool_calls',
                 'message':{'role':'assistant','content':None,'reasoning_content':'G414_PRIVATE_REASONING_SENTINEL',
                 'tool_calls':[{'type':'function','id':f'g414-tool-{self.calls}',
                    'function':{'name':action['name'],'arguments':canonical(args)}}]}}],
                 'usage':{'prompt_tokens':1000,'completion_tokens':500,'total_tokens':1500}}


def qualify(root,output):
    prior,ids=prior_evidence(root)
    old=retrospective(root)
    output.mkdir(parents=True,exist_ok=False)
    cases,comparator=prepare_cases(output/'cases')
    plan={'version':VERSION,'source_sha256':source_hashes(),'prior':prior,'model':MODEL,'seed':SEED,
          'cases':cases,'slots':schedule(),'cap_usd':str(CAP),'matched_reconsiderations':1,'adaptive_reconsiderations':2}
    write(output/'plan.json',plan)
    write(output/'retrospective.json',old)
    write(output/'deterministic_comparator.json',comparator)
    sample=('rcb-01','rcb-03','rcb-05','rcb-07','rcb-08')
    short={**plan,'slots':[next(s for s in plan['slots'] if s['case']==k) for k in sample]}
    fake=Fixture(plan)
    summary=run_campaign(short,ids,output/'cases',output/'fixture',fake,fixture=fake,selector=select,version=VERSION)
    records=[load(p) for p in (output/'fixture').glob('acquisition-*/comparison.json')]
    triggered=[r for r in records if r['acquisition']['status']=='triggered']
    last_cases=[c for c,r in cases.items() if r['remaining']==1]
    checks={'retrospective_two_missed_failures':len(old['additional_cues'])==2,
            'eight_fresh_witnesses':len(cases)==8 and all(r['witness_verification']['valid'] for r in cases.values()),
            'fixed_schedule':len(plan['slots'])==16 and len({(s['case'],s['repetition']) for s in plan['slots']})==16,
            'six_terminal_boundaries':len(last_cases)==6,
            'deterministic_comparator':all(comparator[k]['verification'] and comparator[k]['verification']['valid'] for k in last_cases)
                 and all(comparator[k]['action'] is None for k in cases if k not in last_cases),
            'terminal_choices_not_cued':all(select('release',cases[k]['history'],cases[k]['witness_actions'][0]) is None for k in last_cases),
            'slack_nonterminal_not_cued':all(select('release',cases[k]['history'],{'name':'get_objective'}) is None for k in cases if k not in last_cases),
            'both_domains_final_action_invariant':select('semantic',[{'action':{'name':'test'},'observation':{'terminal':'active','remaining':1}}],{'name':'test'}).reason=='LAST_ACTION_NONTERMINAL',
            'actual_fork_and_receipts':summary['complete'] and summary['accounting_reconciled'] and summary['calls_reserved']==fake.calls
                and summary['triggered']==3 and summary['recorded_branches']==12 and summary['nontriggered_evaluable']==2,
            'baseline_generic_vs_grounded':len(triggered)==3 and summary['mechanism_generic_vs_grounded']['rescue']==3
                 and summary['adaptive_vs_baseline_all_assigned']['rescue']==3
                 and summary['adaptive_vs_baseline_all_assigned']['both_success']==2,
            'no_added_environment_actions':all(b['actions']==1 and b['remaining']==0 and b['start_snapshot']==r['acquisition']['end_snapshot']
                      for r in triggered for b in r['branches'].values()),
            'matched_reconsideration_calls':all(r['branches']['generic']['calls_reserved']==r['branches']['grounded']['calls_reserved']==1
                and r['branches']['baseline']['calls_reserved']==0 for r in triggered),
            'private_reasoning_not_persisted':all('G414_PRIVATE_REASONING_SENTINEL' not in p.read_text(encoding='utf-8') for p in output.rglob('*.json*'))}
    report={'version':VERSION,'valid':all(checks.values()),'checks':checks,'plan_sha256':file_hash(output/'plan.json'),
            'source_sha256':source_hashes(),'live_model_calls':0}
    write(output/'report.json',report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('qualify','run'))
    p.add_argument('--evidence-root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--qualification',type=Path)
    p.add_argument('--confirm-credit-only',action='store_true')
    p.add_argument('--max-usd')
    a=p.parse_args()
    try:
        require(not a.output.exists() and not any(a.output.resolve().is_relative_to((a.evidence_root/r).resolve()) for r in ROOTS),'OUTPUT_NOT_FRESH')
        if a.phase=='qualify':
            require(not a.qualification and not a.confirm_credit_only and not a.max_usd,'OFFLINE_ONLY')
            result=qualify(a.evidence_root,a.output)
            print(canonical(result))
            return 0 if result['valid'] else 2
        require(a.qualification is not None and a.confirm_credit_only and a.max_usd=='10.00','CREDIT_ONLY_MODE_REQUIRED')
        marker=a.evidence_root/MARKER
        require(not marker.exists() and not a.output.resolve().is_relative_to(a.qualification.resolve()),'CAMPAIGN_ALREADY_STARTED')
        report=load(a.qualification/'report.json')
        plan=load(a.qualification/'plan.json')
        prior,ids=prior_evidence(a.evidence_root)
        require(report['version']==plan['version']==VERSION and report['valid'] and len(report['checks'])==13
                and all(report['checks'].values()) and report['live_model_calls']==0
                and report['source_sha256']==plan['source_sha256']==source_hashes()
                and report['plan_sha256']==file_hash(a.qualification/'plan.json') and plan['slots']==schedule()
                and plan['prior']==prior and set(plan['cases'])==set(CASES),'QUALIFICATION_INVALID')
        cases=a.qualification/'cases'
        for case in CASES:
            row=plan['cases'][case]
            require(snapshot_digest(cases/case/'checkpoint.sqlite3')==row['snapshot_sha256']
                    and verify(cases/case/'witness'/'episode.sqlite3')==row['witness_verification'],'QUALIFIED_CHECKPOINT_CHANGED')
        provider=SubQ(os.getenv('SUBQ_API_KEY',''))
        require(provider.discover()['status']=='available','MODEL_NOT_LISTED')
        result=run_campaign(plan,ids,cases,a.output,provider.complete,live=True,marker=marker,selector=select,version=VERSION)
        print(canonical(result))
        return 0 if result['complete'] else 2
    except (ProviderError,OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        print(canonical({'status':'blocked','error':str(exc) if isinstance(exc,ProviderError) else 'LOCAL_TERMINAL_CAMPAIGN_FAILURE'}))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
