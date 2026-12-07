"""Approved G4.10 targeted supplement. Never repeat an attempted slot."""
from __future__ import annotations

import argparse
from decimal import Decimal
import os
from pathlib import Path

from .continuation import receipt_totals, tree_digest
from .discovery_execution import summarize
from .provider import Meter, ProviderError, RESERVATION, SEMANTIC_PROTOCOL, SubQ, canonical
from .semantic_episode import BUDGET
from .semantic_live import CAP, Fixture, load, prepare, run_slot
from .study import file_hash, require, source_hashes, write

VERSION = 'semantic-targeted-supplement-v1'
ORIGINAL_TREE = '08f11ff7b8669f3c4d6edf8931bb8b8e3b99f1cbbe1f0b76ebd8d60e12a2a2b7'
ORIGINAL_PLAN = 'f1ec40e0727dad1e1632fb60bfd9ea4c84aeb81ad7aee551106c94a6e9921b1a'
SELECTED = (12,16,17,18,19,20,21,22,23,24)
OMITTED = (13,14,15,25,26,27,28,29,30)
MARKER = 'g410-semantic-supplement-started.json'


def admit(episode_report, roots, qualification, original):
    plan, ids, episode = prepare(episode_report, roots)
    frozen = load(qualification/'plan.json')
    q = load(qualification/'report.json')
    require(file_hash(qualification/'plan.json') == ORIGINAL_PLAN
            and q['plan_sha256'] == ORIGINAL_PLAN and q['valid']
            and len(q['checks']) == 10 and all(q['checks'].values())
            and q['live_model_calls'] == 0, 'ORIGINAL_QUALIFICATION_MISMATCH')
    current = dict(plan['source_sha256'])
    require(set(current) == set(frozen['source_sha256']) | {'semantic_supplement.py'},
            'SOURCE_SET_CHANGED')
    current.pop('semantic_supplement.py')
    require(current == frozen['source_sha256'] == q['source_sha256'], 'ORIGINAL_SOURCE_CHANGED')
    require({**plan, 'source_sha256': current} == frozen, 'ORIGINAL_PLAN_CHANGED')
    require(tree_digest(original) == ORIGINAL_TREE, 'ORIGINAL_CAMPAIGN_CHANGED')
    setup = load(original/'setup.json')
    require(setup['live'] and setup['plan'] == frozen
            and (original/'setup.json').read_bytes() ==
                (original.parent/'g410-semantic-started.json').read_bytes(),
            'ORIGINAL_MARKER_MISMATCH')
    summary = load(original/'summary.json')
    require(summary['recorded'] == 11 and summary['verified'] == 10
            and summary['infra_invalid_ordinals'] == [11]
            and summary['unattempted_ordinals'] == list(range(12,31))
            and summary['incomplete_ordinals'] == []
            and summary['stop'] == 'TRANSPORT_UNCERTAIN'
            and summary['accounting_reconciled'], 'ORIGINAL_OUTCOMES_CHANGED')
    spent, pending, calls, new_ids = receipt_totals(original)
    require((spent,pending,calls,len(new_ids)) ==
            (Decimal('0.00798512'),RESERVATION,40,39)
            and not ids.intersection(new_ids), 'ORIGINAL_RECEIPTS_MISMATCH')
    rows = []
    for n in range(1,12):
        path = original/f'slot-{n:03d}'
        row = load(path/'result.json')
        require(row['ordinal'] == n and all(row[k] == v for k,v in frozen['slots'][n-1].items())
                and row['calls_sha256'] == file_hash(path/'calls.jsonl'), 'ORIGINAL_SLOT_MISMATCH')
        rows.append(row)
    require(summarize(frozen, rows) == {k:summary[k] for k in summarize(frozen,rows)},
            'ORIGINAL_SUMMARY_MISMATCH')
    selected = tuple(n for n in summary['unattempted_ordinals']
                     if frozen['slots'][n-1]['case'] in ('SR-03','SR-05'))
    require(selected == SELECTED and set(summary['unattempted_ordinals']) ==
            set(SELECTED) | set(OMITTED), 'SUPPLEMENT_SELECTION_MISMATCH')
    exposure = Decimal(frozen['prior']['carried_unresolved_usd'])+spent+pending
    require(exposure == Decimal(summary['total_exposure_usd']) == Decimal('3.00134192')
            and CAP-exposure >= RESERVATION, 'ORIGINAL_EXPOSURE_MISMATCH')
    supplement = {'version':VERSION, 'original_plan_sha256':ORIGINAL_PLAN,
                  'original_tree':ORIGINAL_TREE, 'source_sha256':source_hashes(),
                  'original_exposure_usd':str(exposure), 'cap_usd':str(CAP),
                  'image_id':frozen['image_id'], 'original_ordinals':list(SELECTED),
                  'intentionally_omitted_ordinals':list(OMITTED),
                  'slots':[frozen['slots'][n-1] for n in SELECTED],
                  'max_consecutive_transport_uncertainties':2,
                  'max_total_transport_uncertainties':3}
    return supplement, frozen, rows, ids | new_ids, episode


def campaign(plan, frozen, previous, ids, output, request, *, live=False, marker=None, fixture=None):
    require(not output.exists() and ((live and marker is not None and not marker.exists() and fixture is None)
            or (not live and marker is None and fixture is not None)), 'CAMPAIGN_ALREADY_STARTED_OR_INVALID_MODE')
    setup = {'version':VERSION,'live':live,'plan':plan,'output':str(output.resolve())}
    if live:
        write(marker,setup)
    output.mkdir(parents=True,exist_ok=False)
    write(output/'setup.json',setup)
    base = Decimal(plan['original_exposure_usd'])
    spent = pending = Decimal(0)
    calls = total = consecutive = 0
    shared = set(ids)
    rows = []
    stop = None
    try:
        for n,slot in zip(plan['original_ordinals'],plan['slots'],strict=True):
            available = CAP-base-spent-pending
            require(available >= RESERVATION,'CAMPAIGN_RESERVATION_LIMIT')
            meter = Meter(output/f'slot-{n:03d}',min(Decimal('1.50'),available),BUDGET+1,
                          protocol=SEMANTIC_PROTOCOL,response_ids=shared)
            if fixture is not None:
                fixture.begin(slot,n)
            row = run_slot(slot,n,meter,request,plan['image_id'])
            write(meter.path.parent/'result.json',row)
            rows.append(row)
            spent += meter.spent
            pending += meter.pending
            calls += meter.calls
            if row['infra_invalid']:
                if row['status'] != 'TRANSPORT_UNCERTAIN' or meter.pending != RESERVATION:
                    stop = row['status']
                    break
                total += 1
                consecutive += 1
                if consecutive >= 2 or total >= 3:
                    stop = 'TRANSPORT_UNCERTAINTY_LIMIT'
                    break
            else:
                consecutive = 0
    except (ProviderError,OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        stop = str(exc) if isinstance(exc,ProviderError) else 'LOCAL_CAMPAIGN_FAILURE'
    reconciled = False
    try:
        actual_spent,actual_pending,actual_calls,new_ids = receipt_totals(output)
        reconciled = ((actual_spent,actual_pending,actual_calls)==(spent,pending,calls)
                      and not ids.intersection(new_ids) and shared == ids | new_ids
                      and len(new_ids)==actual_calls-int(actual_pending/RESERVATION))
        spent,pending,calls=actual_spent,actual_pending,actual_calls
    except (ProviderError,OSError,ValueError,TypeError,KeyError,RecursionError):
        pass
    if not reconciled and stop is None:
        stop='RECEIPTS_NOT_RECONCILED'
    seen={r['ordinal'] for r in rows}
    incomplete=[n for n in plan['original_ordinals'] if n not in seen and (output/f'slot-{n:03d}').exists()]
    missing=[n for n in plan['original_ordinals'] if n not in seen and n not in incomplete]
    result={**summarize(plan,rows),'version':VERSION,'live':live,'stop':stop,
            'schedule_exhausted':len(rows)==len(plan['slots']),
            'complete':len(rows)==len(plan['slots']) and reconciled and stop is None
                       and not any(r['infra_invalid'] for r in rows),
            'accounting_reconciled':reconciled,'calls_reserved':calls,'estimated_usd':str(spent),
            'unresolved_reserved_usd':str(pending),'total_exposure_usd':str(base+spent+pending),
            'cap_usd':str(CAP),'transport_uncertainties':total,'incomplete_ordinals':incomplete,
            'unattempted_ordinals':missing,'infra_invalid_ordinals':[r['ordinal'] for r in rows if r['infra_invalid']],
            'intentionally_omitted_ordinals':plan['intentionally_omitted_ordinals'],
            'combined_original_denominator':summarize(frozen,previous+rows)}
    write(output/'summary.json',result)
    return result


class Fake(Fixture):
    def __init__(self,report,failures=None):
        super().__init__(report)
        self.failures=failures or {}

    def begin(self,slot,n):
        super().begin(slot)
        self.failure=self.failures.get(n)

    def __call__(self,payload):
        if self.failure:
            self.calls+=1
            raise ProviderError(self.failure)
        return super().__call__(payload)


def qualify(plan,frozen,previous,ids,episode,output):
    output.mkdir(parents=True,exist_ok=False)
    write(output/'plan.json',plan)
    checks={}
    # Exercise one real cache repair and one protected control through the unchanged runner.
    positions=(0,4)
    short={**plan,'original_ordinals':[plan['original_ordinals'][i] for i in positions],
           'slots':[plan['slots'][i] for i in positions]}
    fake=Fake(episode)
    good=campaign(short,frozen,previous,ids,output/'valid',fake,fixture=fake)
    checks['both_target_families_verify']=good['complete'] and good['verified']==2 and good['accounting_reconciled']
    # Fail an independent slot, then allow the next. Verify separate stop limits.
    def scenario(name,failures):
        fake=Fake(episode,failures)
        return campaign(plan,frozen,previous,ids,output/name,fake,fixture=fake)
    consecutive=scenario('consecutive',{16:'TRANSPORT_UNCERTAIN',17:'TRANSPORT_UNCERTAIN'})
    checks['consecutive_limit_independent_of_total']=(
        consecutive['recorded']==3 and consecutive['verified']==1
        and consecutive['infra_invalid_ordinals']==[16,17]
        and consecutive['stop']=='TRANSPORT_UNCERTAINTY_LIMIT' and consecutive['accounting_reconciled'])
    total=scenario('total',{12:'TRANSPORT_UNCERTAIN',17:'TRANSPORT_UNCERTAIN',19:'TRANSPORT_UNCERTAIN'})
    checks['nonconsecutive_total_limit']=(total['recorded']==5 and total['verified']==2
        and total['infra_invalid_ordinals']==[12,17,19]
        and total['stop']=='TRANSPORT_UNCERTAINTY_LIMIT' and total['accounting_reconciled'])
    auth=scenario('auth',{12:'HTTP_401'})
    checks['other_infrastructure_stops']=(auth['recorded']==1 and auth['stop']=='HTTP_401' and auth['accounting_reconciled'])
    checks['original_ordinals_preserved']=all(r['ordinal'] in SELECTED for p in output.glob('*/slot-*/result.json') for r in [load(p)])
    checks['cap_includes_original_exposure']=all(Decimal(r['total_exposure_usd'])<=CAP and
        Decimal(r['total_exposure_usd'])==Decimal(plan['original_exposure_usd'])+
        Decimal(r['estimated_usd'])+Decimal(r['unresolved_reserved_usd']) for r in (good,consecutive,total,auth))
    checks['combined_denominator_preserved']=all(r['combined_original_denominator']['assigned']==30 for r in (good,consecutive,total,auth))
    blocked_plan={**plan,'original_exposure_usd':str(CAP-RESERVATION+Decimal('0.00000001'))}
    fake=Fake(episode)
    capped=campaign(blocked_plan,frozen,previous,ids,output/'cap',fake,fixture=fake)
    checks['cap_prevents_dispatch']=(capped['stop']=='CAMPAIGN_RESERVATION_LIMIT'
                                   and capped['recorded']==0 and capped['calls_reserved']==fake.calls==0
                                   and capped['accounting_reconciled'])
    marker=output/'existing-marker.json'
    write(marker,{'fixture':True})
    fake=Fake(episode)
    try:
        campaign(plan,frozen,previous,ids,output/'denied',fake,live=True,marker=marker)
    except ProviderError as exc:
        checks['existing_marker_prevents_dispatch']=(str(exc)=='CAMPAIGN_ALREADY_STARTED_OR_INVALID_MODE'
            and fake.calls==0 and not (output/'denied').exists() and load(marker)=={'fixture':True})
    else:
        checks['existing_marker_prevents_dispatch']=False
    checks['no_private_reasoning_persisted']=all('G410_PRIVATE_REASONING_SENTINEL' not in p.read_text(encoding='utf-8') for p in output.rglob('*.json*'))
    report={'version':VERSION,'valid':all(checks.values()),'checks':checks,
            'plan_sha256':file_hash(output/'plan.json'),'source_sha256':source_hashes(),'live_model_calls':0}
    write(output/'report.json',report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('qualify','run'))
    for name in ('episode-report','g47','g48','g49','original-qualification','original','output'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--qualification',type=Path)
    p.add_argument('--confirm-credit-only',action='store_true')
    p.add_argument('--max-usd')
    a=p.parse_args()
    roots=(a.g47,a.g48,a.g49)
    try:
        require(not a.output.exists() and not any(a.output.resolve().is_relative_to(r.resolve()) for r in (*roots,a.original,a.original_qualification)),
                'OUTPUT_NOT_FRESH')
        plan,frozen,rows,ids,episode=admit(a.episode_report,roots,a.original_qualification,a.original)
        if a.phase=='qualify':
            require(not a.qualification and not a.confirm_credit_only and not a.max_usd,'OFFLINE_ONLY')
            result=qualify(plan,frozen,rows,ids,episode,a.output)
        else:
            require(a.qualification is not None and a.confirm_credit_only and a.max_usd=='5.00','EXPLICIT_LIVE_AUTHORIZATION_REQUIRED')
            marker=a.original.parent/MARKER
            require(not marker.exists() and not a.output.resolve().is_relative_to(a.qualification.resolve()),'CAMPAIGN_ALREADY_STARTED')
            report=load(a.qualification/'report.json')
            require(report['version']==VERSION and report['valid'] and len(report['checks'])==10
                    and all(report['checks'].values()) and report['source_sha256']==source_hashes()
                    and report['live_model_calls']==0 and report['plan_sha256']==file_hash(a.qualification/'plan.json')
                    and plan==load(a.qualification/'plan.json'),'QUALIFICATION_INVALID')
            provider=SubQ(os.getenv('SUBQ_API_KEY',''))
            require(provider.discover()['status']=='available','MODEL_NOT_LISTED')
            result=campaign(plan,frozen,rows,ids,a.output,provider.complete,live=True,marker=marker)
        print(canonical(result))
        return 0 if (result.get('valid') if a.phase=='qualify' else result['complete']) else 2
    except (ProviderError,OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
        print(canonical({'status':'blocked','error':str(exc) if isinstance(exc,ProviderError) else 'LOCAL_SUPPLEMENT_FAILURE'}))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
