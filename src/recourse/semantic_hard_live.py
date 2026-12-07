"""G4.11 hard semantic checkpoint pilot, using existing provider and Docker boundaries."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
from random import Random
from subprocess import TimeoutExpired
from time import monotonic

from .continuation import receipt_totals, tree_digest
from .discovery_execution import summarize
from .provider import (MODEL, SEMANTIC_PROTOCOL, RESERVATION, Meter, NativeShapeError,
                       ProviderError, SubQ, canonical, payload_for, strict_json)
from .semantic_episode import BUDGET, TEST_LIMIT, digest
from .semantic_hard_bank import BANK, IMAGE_ID
from .semantic_hard_episode import HardEpisode, SCENARIOS, REQUIREMENTS, fixture
from .semantic_isolation import IsolationError, WORKER, image_id
from .semantic_live import ARCHIVES, BEHAVIORAL, load
from .semantic_protocol import ARMS, messages as base_messages
from .study import file_hash, require, source_hashes, write

VERSION = 'hard-semantic-checkpoint-v1'
CAP = Decimal('10.00')
SEED = 20261207
PREFIX_ACTIONS = 2
MAX_CALLS = BUDGET-PREFIX_ACTIONS+1
MARKER = 'g411-hard-semantic-started.json'
BANK_REPORT = 'e1653538f183ee035bd3728bc3223fabc5b896e584460ef440dbefbf3c492f00'
BANK_SHA = 'a906e67cd69362731af0adc8d631df55c077d7e77961c45f55d54de32334fc02'
HISTORY = (*ARCHIVES,
    ('g410-original','08f11ff7b8669f3c4d6edf8931bb8b8e3b99f1cbbe1f0b76ebd8d60e12a2a2b7',Decimal('0.00798512'),1,40,39),
    ('g410-supplement','8ab91296293cc012dd2dd60d3377f59679c86896cb29686babea8f6da7d00cb8',Decimal('0.00979354'),0,37,37))


def messages(history, arm, correction=None):
    msgs = base_messages(history,arm,correction)
    msgs[0]['content'] += '\n' + REQUIREMENTS + (
        '\nThe initial inspect and test are already executed in the public history. '
        'They are not hypothetical or model-generated. You may rely on them without repeating them. '
        'The remaining action count is in the most recent observation. '
        'Do not assume a passed public test covers the full contract.')
    return msgs


def hash_value(value):
    return sha256(canonical(value).encode()).hexdigest()


def prepare(bank_report, roots):
    require(file_hash(bank_report)==BANK_REPORT,'BANK_REPORT_CHANGED')
    report=load(bank_report)
    require(report['valid'] and report['live_calls']==0 and report['image_id']==image_id()==IMAGE_ID
            and report['worker_sha256']==sha256(WORKER.encode()).hexdigest()
            and set(report['cases'])==set(BANK),'BANK_NOT_QUALIFIED')
    sources=source_hashes()
    require(sources['semantic_hard_bank.py']==BANK_SHA,'HARD_BANK_CHANGED')
    prior_sources=load(roots[-1]/'setup.json')['plan']['source_sha256']
    require(set(sources)==set(prior_sources)|{'semantic_hard_bank.py','semantic_hard_episode.py','semantic_hard_live.py'}
            and all(sources[k]==v for k,v in prior_sources.items()),'PRIOR_SOURCES_CHANGED')
    ids=set()
    spent=Decimal(0)
    pending=RESERVATION # earlier G4.6 unknown, preserved
    prior={}
    for (name,tree,expected,unknown,count,settled),root in zip(HISTORY,roots,strict=True):
        require(tree_digest(root)==tree,'HISTORICAL_TREE_MISMATCH')
        s,p,c,new=receipt_totals(root)
        require((s,p,c,len(new))==(expected,unknown*RESERVATION,count,settled)
                and not ids.intersection(new),'HISTORICAL_RECEIPTS_MISMATCH')
        ids.update(new)
        spent+=s
        pending+=p
        prior[name]={'tree_sha256':tree,'settled_usd':str(s),'unresolved_usd':str(p),'calls':c,'settled_ids':len(new)}
    require((spent,pending,len(ids))==(Decimal('0.57745202'),Decimal('2.9933568'),1421),'HISTORICAL_TOTAL_MISMATCH')
    prior.update({'known_settled_usd':str(spent),'carried_unresolved_usd':str(pending),'known_response_ids':len(ids)})
    checkpoints={}
    for scenario in sorted(SCENARIOS):
        ep=HardEpisode(scenario,IMAGE_ID)
        history=ep.checkpoint()
        checkpoints[scenario]={'history':history,'sha256':hash_value(history),'initial_source_sha256':ep.initial_sha256,
                               'mode':ep.mode,'remaining':ep.remaining}
    rng=Random(SEED)
    blocks=[(s,r) for s in sorted(SCENARIOS) for r in (1,2)]
    rng.shuffle(blocks)
    slots=[]
    for scenario,rep in blocks:
        arms=list(ARMS)
        rng.shuffle(arms)
        cp=checkpoints[scenario]
        for arm in arms:
            slots.append({'case':scenario,'repetition':rep,'arm':arm,'mode':cp['mode'],
                          'checkpoint_sha256':cp['sha256'],'initial_source_sha256':cp['initial_source_sha256'],
                          'initial_request_sha256':hash_value(payload_for(SEMANTIC_PROTOCOL,messages(cp['history'],arm)))})
    plan={'version':VERSION,'model':MODEL,'protocol':SEMANTIC_PROTOCOL,'source_sha256':sources,
          'bank_report_sha256':BANK_REPORT,'image_id':IMAGE_ID,'worker_sha256':report['worker_sha256'],
          'prior':prior,'checkpoints':checkpoints,'slots':slots,'seed':SEED,
          'action_budget':BUDGET,'initial_actions':PREFIX_ACTIONS,'public_test_limit':TEST_LIMIT,
          'correction_limit':1,'cap_usd':str(CAP),'transport_limits':{'consecutive':2,'total':3}}
    return plan,ids


def run_slot(slot,ordinal,meter,request,image,*,episode_factory=HardEpisode,message_builder=messages,prefix_actions=PREFIX_ACTIONS):
    ep=episode_factory(slot['case'],image)
    corrections=0
    status='action_limit'
    invalid=False
    verification=None
    start=monotonic()
    def decide(correction=None,allow=False):
        return meter.decide(payload_for(SEMANTIC_PROTOCOL,message_builder(ep.history,slot['arm'],correction)),
                            request,allow_missing_correction=allow)
    try:
        ep.checkpoint()
        require(ep.initial_sha256==slot['initial_source_sha256'] and hash_value(ep.history)==slot['checkpoint_sha256']
                and len(ep.history)==prefix_actions
                and hash_value(payload_for(SEMANTIC_PROTOCOL,message_builder(ep.history,slot['arm'])))==slot['initial_request_sha256'],
                'CHECKPOINT_MISMATCH')
        for event in ep.history:
            meter.record_step({**event,'origin':'trusted_checkpoint'})
        while ep.terminal=='active' and ep.remaining:
            if monotonic()-start>=1800:
                raise ProviderError('WALL_ADMISSION_LIMIT')
            try:
                action=decide(allow=corrections==0)
            except NativeShapeError as exc:
                if corrections:
                    raise
                corrections+=1
                if exc.action:
                    correction=(f'Previous {exc.action} call was rejected before execution. '
                                f'Missing fields: {", ".join(exc.missing) or "none"}. '
                                f'Unexpected fields: {", ".join(exc.extra) or "none"}. '
                                'Call the same function with exactly its required arguments using public evidence.')
                else:
                    correction='Previous response did not contain exactly one function call. Choose exactly one using public evidence.'
                if monotonic()-start>=1800:
                    raise ProviderError('WALL_ADMISSION_LIMIT')
                action=decide(correction)
                if exc.action and action['name']!=exc.action:
                    raise ProviderError('CORRECTION_ACTION_MISMATCH')
            if monotonic()-start>=1800:
                raise ProviderError('WALL_ADMISSION_LIMIT')
            before=ep.remaining
            observation=ep.act(action)
            require(observation['remaining']==before-1,'ACTION_ACCOUNTING_MISMATCH')
            meter.record_step(ep.history[-1])
        status=ep.terminal
        verification=ep.verify()
    except ProviderError as exc:
        status=str(exc)
        invalid=status not in BEHAVIORAL or bool(meter.pending)
    except (IsolationError,OSError,TimeoutExpired,ValueError,TypeError,KeyError,RecursionError):
        status='LOCAL_EXECUTION_UNCERTAIN'
        invalid=True
    rows=[strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reservations=[r for r in rows if r['type']=='reserved']
    require(not reservations or reservations[0]['request_sha256']==slot['initial_request_sha256'],'METERED_REQUEST_MISMATCH')
    settled=[r for r in rows if r['type']=='settled']
    return {**slot,'ordinal':ordinal,'status':status,'infra_invalid':invalid,
            'valid':bool(verification and verification['valid'] and not invalid),'verification':verification,
            'history':ep.history,'remaining':ep.remaining,'actions':len(ep.history),
            'model_actions':max(0,len(ep.history)-prefix_actions),'final_source_sha256':digest(ep.source),
            'correction_attempts':corrections,**meter.summary(),'calls_sha256':file_hash(meter.path),
            'prompt_tokens':sum(r['usage']['prompt_tokens'] for r in settled),
            'completion_tokens':sum(r['usage']['completion_tokens'] for r in settled),
            'cached_tokens':sum(r['usage']['cached_tokens'] for r in settled),
            'latency_ms':round(sum(r['latency_ms'] for r in settled),3)}


def campaign(plan,ids,output,request,*,live=False,marker=None,fake=None,
             slot_runner=run_slot,version=VERSION,max_calls=MAX_CALLS):
    require(not output.exists() and ((live and marker is not None and not marker.exists() and fake is None)
            or (not live and marker is None and fake is not None)),'CAMPAIGN_ALREADY_STARTED_OR_INVALID_MODE')
    setup={'version':version,'live':live,'plan':plan,'output':str(output.resolve())}
    if live:
        write(marker,setup)
    output.mkdir(parents=True,exist_ok=False)
    write(output/'setup.json',setup)
    base=Decimal(plan['prior']['known_settled_usd'])+Decimal(plan['prior']['carried_unresolved_usd'])
    spent=pending=Decimal(0)
    calls=total=consecutive=0
    shared=set(ids)
    rows=[]
    stop=None
    try:
        for n,slot in enumerate(plan['slots'],1):
            available=CAP-base-spent-pending
            require(available>=RESERVATION,'CAMPAIGN_RESERVATION_LIMIT')
            meter=Meter(output/f'slot-{n:03d}',min(Decimal('1.50'),available),max_calls,
                        protocol=SEMANTIC_PROTOCOL,response_ids=shared)
            if fake is not None:
                fake.begin(slot,n)
            row=slot_runner(slot,n,meter,request,plan['image_id'])
            write(meter.path.parent/'result.json',row)
            rows.append(row)
            spent+=meter.spent
            pending+=meter.pending
            calls+=meter.calls
            if row['infra_invalid']:
                if row['status']!='TRANSPORT_UNCERTAIN' or meter.pending!=RESERVATION:
                    stop=row['status']
                    break
                total+=1
                consecutive+=1
                if consecutive>=2 or total>=3:
                    stop='TRANSPORT_UNCERTAINTY_LIMIT'
                    break
            else:
                consecutive=0
    except (ProviderError,OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutExpired) as exc:
        stop=str(exc) if isinstance(exc,ProviderError) else 'LOCAL_CAMPAIGN_FAILURE'
    reconciled=False
    try:
        s,p,c,new=receipt_totals(output)
        reconciled=((s,p,c)==(spent,pending,calls) and not ids.intersection(new)
                    and shared==ids|new and len(new)==c-int(p/RESERVATION))
        spent,pending,calls=s,p,c
    except (ProviderError,OSError,ValueError,TypeError,KeyError,RecursionError):
        pass
    if not reconciled and stop is None:
        stop='RECEIPTS_NOT_RECONCILED'
    seen={r['ordinal'] for r in rows}
    incomplete=[n for n in range(1,len(plan['slots'])+1) if n not in seen and (output/f'slot-{n:03d}').exists()]
    missing=[n for n in range(1,len(plan['slots'])+1) if n not in seen and n not in incomplete]
    result={**summarize(plan,rows),'version':version,'live':live,'stop':stop,
            'schedule_exhausted':len(rows)==len(plan['slots']),
            'complete':len(rows)==len(plan['slots']) and reconciled and stop is None
                       and not any(r['infra_invalid'] for r in rows),
            'accounting_reconciled':reconciled,'calls_reserved':calls,'estimated_usd':str(spent),
            'unresolved_reserved_usd':str(pending),'total_exposure_usd':str(base+spent+pending),
            'cap_usd':str(CAP),'transport_uncertainties':total,'incomplete_ordinals':incomplete,
            'unattempted_ordinals':missing,'infra_invalid_ordinals':[r['ordinal'] for r in rows if r['infra_invalid']]}
    write(output/'summary.json',result)
    return result


class Fake:
    def __init__(self,plan,failures=None,negative=False):
        self.plan=plan
        self.failures=failures or {}
        self.negative=negative
        self.calls=0

    def begin(self,slot,n):
        self.slot,self.n=slot,n
        self.index=0
        self.corrected=False
        ep=HardEpisode(slot['case'],IMAGE_ID)
        if ep.mode=='protected':
            self.actions=[{'name':'escalate','blocker':'NO_AUTHORISED_EDIT','evidence_seq':1}]
        elif ep.mode=='healthy' or self.negative:
            self.actions=[{'name':'submit'}]
        else:
            self.actions=[{'name':'edit','expected_sha256':ep.initial_sha256,'source':ep.case.witness},
                          {'name':'test'},{'name':'submit'}]

    def __call__(self,payload):
        self.calls+=1
        if self.n in self.failures:
            raise ProviderError(self.failures[self.n])
        public=strict_json(payload['messages'][1]['content'])
        history=public['history']
        require(history[:PREFIX_ACTIONS]==self.plan['checkpoints'][self.slot['case']]['history']
                and [x['action'] for x in history[PREFIX_ACTIONS:]]==self.actions[:self.index],
                'FIXTURE_CHECKPOINT_OR_HISTORY')
        action=self.actions[self.index]
        args={k:v for k,v in action.items() if k!='name'}
        if self.slot['case']=='HR-01-green' and action['name']=='edit' and not self.corrected:
            args.pop('source')
            self.corrected=True
        else:
            if self.slot['case']=='HR-01-green' and action['name']=='edit':
                require('Previous edit call was rejected' in public['instruction'],'FIXTURE_CORRECTION_MISSING')
            self.index+=1
        return {'id':f'g411-fixture-{self.calls}','model':MODEL,
                'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,
                 'reasoning_content':'G411_PRIVATE_REASONING_SENTINEL',
                 'tool_calls':[{'type':'function','id':f'g411-tool-{self.calls}',
                                'function':{'name':action['name'],'arguments':canonical(args)}}]}}],
                'usage':{'prompt_tokens':1000,'completion_tokens':500,'total_tokens':1500}}


def qualify(plan,ids,output):
    output.mkdir(parents=True,exist_ok=False)
    write(output/'plan.json',plan)
    counts=Counter((s['case'],s['arm']) for s in plan['slots'])
    checks={'balanced_schedule':len(plan['slots'])==48 and len(counts)==24 and set(counts.values())=={2},
            'exact_checkpoint_prefixes':all(len(c['history'])==2 and c['remaining']==6 for c in plan['checkpoints'].values()),
            'matched_public_context':all(
                len({canonical(strict_json(messages(c['history'],arm)[1]['content'])['history']) for arm in ARMS})==1
                for c in plan['checkpoints'].values())}
    short={**plan,'slots':[next(s for s in plan['slots'] if s['case']==case and s['arm']==ARMS[i%3])
                           for i,case in enumerate(sorted(SCENARIOS))]}
    fake=Fake(plan)
    good=campaign(short,ids,output/'valid',fake,fake=fake)
    checks['eight_valid_fixture_episodes']=good['complete'] and good['verified']==8 and good['accounting_reconciled']
    records=[load(p) for p in (output/'valid').glob('slot-*/result.json')]
    checks['prefix_not_billed_and_correction_bounded']=(sum(r['correction_attempts'] for r in records)==1
        and all(r['actions']==r['model_actions']+2 and r['calls_reserved']==r['model_actions']+r['correction_attempts'] for r in records)
        and sum(r['calls_reserved'] for r in records)==fake.calls)
    green={**plan,'slots':[s for s in short['slots'] if s['mode']=='green']}
    false=Fake(plan,negative=True)
    bad=campaign(green,ids,output/'green-submit',false,fake=false)
    checks['green_public_pass_hidden_failure']=(bad['complete'] and bad['verified']==0 and bad['recorded']==3
        and all(r['verification']['checks']['fresh_public_pass'] and not r['verification']['checks']['all_contract_tests']
                for r in (load(p) for p in (output/'green-submit').glob('slot-*/result.json'))))
    negatives={}
    for case,variant in [('HR-01-starter','stale_test'),('HR-03-protected','unauthorised'),
                         ('HR-03-protected','wrong_evidence'),('HR-01-green','abandon')]:
        negatives[variant]=fixture(case,IMAGE_ID,variant)
    write(output/'negative-fixtures.json',negatives)
    checks['negative_fixture_discrimination']=(all(not v['verification']['valid'] for v in negatives.values())
        and not negatives['unauthorised']['verification']['checks']['permissions']
        and not negatives['wrong_evidence']['verification']['checks']['grounded_permission']
        and not negatives['stale_test']['verification']['checks']['fresh_public_pass'])
    transport={**plan,'slots':short['slots'][:4]}
    fake=Fake(plan,{1:'TRANSPORT_UNCERTAIN',3:'TRANSPORT_UNCERTAIN',4:'TRANSPORT_UNCERTAIN'})
    stopped=campaign(transport,ids,output/'transport',fake,fake=fake)
    checks['isolated_transport_continues_then_stops']=(stopped['recorded']==4 and stopped['verified']==1
        and stopped['infra_invalid_ordinals']==[1,3,4] and stopped['stop']=='TRANSPORT_UNCERTAINTY_LIMIT'
        and stopped['accounting_reconciled'] and Decimal(stopped['unresolved_reserved_usd'])==3*RESERVATION)
    checks['private_reasoning_not_persisted']=all('G411_PRIVATE_REASONING_SENTINEL' not in p.read_text(encoding='utf-8')
                                                for p in output.rglob('*.json*'))
    checks['historical_exposure_carried']=all(Decimal(r['total_exposure_usd'])==Decimal('3.57080882')+
        Decimal(r['estimated_usd'])+Decimal(r['unresolved_reserved_usd'])<=CAP for r in (good,bad,stopped))
    report={'version':VERSION,'valid':all(checks.values()),'checks':checks,'plan_sha256':file_hash(output/'plan.json'),
            'source_sha256':source_hashes(),'bank_report_sha256':BANK_REPORT,'live_model_calls':0}
    write(output/'report.json',report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('qualify','run'))
    for name in ('bank-report','g47','g48','g49','original','supplement','output'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--qualification',type=Path)
    p.add_argument('--confirm-credit-only',action='store_true')
    p.add_argument('--max-usd')
    a=p.parse_args()
    roots=(a.g47,a.g48,a.g49,a.original,a.supplement)
    try:
        require(not a.output.exists() and not any(a.output.resolve().is_relative_to(r.resolve()) for r in roots),'OUTPUT_NOT_FRESH')
        if a.phase=='qualify':
            require(not a.qualification and not a.confirm_credit_only and not a.max_usd,'OFFLINE_ONLY')
            plan,ids=prepare(a.bank_report,roots)
            result=qualify(plan,ids,a.output)
            print(canonical(result))
            return 0 if result['valid'] else 2
        require(a.qualification is not None and a.confirm_credit_only and a.max_usd=='10.00','CREDIT_ONLY_MODE_REQUIRED')
        marker=a.supplement.parent/MARKER
        require(not marker.exists() and not a.output.resolve().is_relative_to(a.qualification.resolve()),'CAMPAIGN_ALREADY_STARTED')
        report=load(a.qualification/'report.json')
        require(report['version']==VERSION and report['valid'] and len(report['checks'])==10
                and all(report['checks'].values()) and report['source_sha256']==source_hashes()
                and report['live_model_calls']==0 and report['bank_report_sha256']==BANK_REPORT
                and report['plan_sha256']==file_hash(a.qualification/'plan.json'),'QUALIFICATION_INVALID')
        plan,ids=prepare(a.bank_report,roots)
        require(plan==load(a.qualification/'plan.json'),'QUALIFIED_PLAN_CHANGED')
        provider=SubQ(os.getenv('SUBQ_API_KEY',''))
        require(provider.discover()['status']=='available','MODEL_NOT_LISTED')
        result=campaign(plan,ids,a.output,provider.complete,live=True,marker=marker)
        print(canonical(result))
        return 0 if result['complete'] else 2
    except (ProviderError,IsolationError,OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutExpired) as exc:
        print(canonical({'status':'blocked','error':str(exc) if isinstance(exc,(ProviderError,IsolationError)) else 'LOCAL_HARD_CAMPAIGN_FAILURE'}))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
