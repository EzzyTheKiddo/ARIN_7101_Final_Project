"""M5 E5-E7 figures from the existing, hash-verified development summaries."""
from __future__ import annotations
import itertools
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

if __package__:
    from . import m5_visuals as base
else:
    import m5_visuals as base

SCENARIOS, METHODS, METRICS = base.SCENARIOS, base.METHODS, base.METRICS
STAGES = ('E5', 'E5d', 'E6', 'E7')
LABELS = {'resolved_k9':'Candidates: 9', 'resolved_k12':'Candidates: 12',
    'without_resolve_pronouns':'Remove pronoun resolution', 'without_normalize_aliases':'Remove alias normalization',
    'without_preserve_focus':'Remove focus retention', 'algorithm_seeds_5':'5 algorithm seeds (vs 2)',
    'resolved_budget_128':'Budget: 128', 'resolved_budget_512':'Budget: 512',
    'prior_01':'Prior precision: 0.1', 'prior_10':'Prior precision: 10',
    'refit_1':'Refit each arm: every feedback', 'refit_10':'Refit each arm: every 10 feedbacks',
    'p_recent_abrupt_after_0p9':'Later recent-query probability: 0.9',
    'p_recent_abrupt_after_0p5':'Later recent-query probability: 0.5',
    'update_probability_0p1':'Fact update probability: 0.1', 'update_probability_0p5':'Fact update probability: 0.5',
    'initial_conflict_fraction_0p0':'Initial conflict fraction: 0', 'initial_conflict_fraction_0p5':'Initial conflict fraction: 0.5',
    'alias_probability_0p0':'Alias probability: 0', 'alias_probability_1p0':'Alias probability: 1',
    'n_projects_3':'Number of projects: 3', 'n_projects_12':'Number of projects: 12', 'default':'Default'}
VARIANTS = {'E5': list(LABELS)[:6], 'E5d': list(LABELS)[6:8],
            'E6':list(LABELS)[8:12], 'E7':list(LABELS)[12:22]}
require, close, grid = base._require, base._close, base._grid


def specifications(stage, cfg):
    rows = [dict(id='default', config={}, adapter={}, rebuild='none')]
    def add(name, config=None, adapter=None, rebuild='none'):
        rows.append(dict(id=name, config=config or {}, adapter=adapter or {}, rebuild=rebuild))
    if stage=='E5':
        for k in (9,12): add('resolved_k'+str(k), adapter={'resolved_top_k':k}, rebuild='arms')
        for name in ('resolve_pronouns','normalize_aliases','preserve_focus'):
            add('without_'+name, adapter={name:False}, rebuild='arms')
        add('algorithm_seeds_5', {'algorithm_seeds':[17,37,53,71,89]})
    if stage=='E5d':
        for budget in (128,512): add('resolved_budget_'+str(budget), {'budgets':dict(cfg['budgets'],resolved_tfidf=budget)}, rebuild='arms')
    if stage=='E6':
        for value,name in ((.1,'01'),(10.,'10')): add('prior_'+name, {'prior_precision':value})
        for value in (1,10): add('refit_'+str(value), {'refit_every':value})
    if stage=='E7':
        for name,values in [('p_recent_abrupt_after',[.9,.5]),('update_probability',[.1,.5]),
            ('initial_conflict_fraction',[0.,.5]),('alias_probability',[0.,1.]),('n_projects',[3,12])]:
            for value in values: add(name+'_'+str(value).replace('.','p'), {name:value}, rebuild='environment')
    return rows


def load_extensions(results):
    root=Path(results['source_dir']); cfg=results['config']
    required=['plans/'+s+'.json' for s in STAGES]+['E5_alias_variant_effects.csv','E5d_alias_variant_effects.csv']
    require(set(required).issubset(results['source_files']), 'Extension source files not bound')
    verification=json.loads((root/'verification.json').read_text(encoding='utf-8'))
    seeds=verification['dialogue_seeds']; n=cfg['n_dev_per_scenario']
    all_tables={name:pd.read_csv(root/(name+'.csv')) for name in ['method_metrics','algorithm_seed_spread',
        'variant_effects','variant_dialogue_differences','selector_diagnostics']}
    output={}
    for stage in STAGES:
        plan=json.loads((root/'plans'/f'{stage}.json').read_text(encoding='utf-8'))
        require(plan['config']==cfg and plan['dialogue_seeds']==seeds and plan['profile']=='development'
            and plan['stage']==stage and plan['formal'] is False and plan['fixture'] is False,
            stage+': plan/configuration differs')
        specs=specifications(stage,cfg)
        require(plan['variants']==specs, stage+': variant design differs')
        names=['default',*VARIANTS[stage]]
        runs=[r for r in verification['runs'] if r['stage']==stage]
        require(len(runs)==1 and runs[0]['fixture'] is False and runs[0]['formal_generated'] is False,
            stage+': execution metadata differs')
        run=runs[0]
        reference=next(r for r in verification['runs'] if r['stage']=='E1')
        require(run['source']['manifest_sha256']==reference['source']['manifest_sha256']
            and run['source']['outcomes_sha256']==reference['source']['outcomes_sha256'], stage+': source identity differs')
        require([v['variant'] for v in run['variants']]==names, stage+': executed variants differ')
        tables={key:f[f.stage.eq(stage)].copy() for key,f in all_tables.items()}
        mm,spread,effects,pairs,diagnostics=(tables[k] for k in all_tables)
        grid(mm,['scenario','variant','method'],itertools.product(SCENARIOS,names,METHODS),stage+' methods')
        base._finite(mm,[*METRICS,'n','algorithm_seed_count','lambda'],stage)
        require(mm.n.eq(n).all() and mm['lambda'].eq(cfg['lambda']).all(),stage+': sample size/lambda differs')
        require(mm[['y','coverage','outdated']].ge(0).all().all() and mm[['y','coverage','outdated']].le(1).all().all()
            and mm.cost.ge(0).all(),stage+': invalid metric ranges')
        close(mm.utility,mm.y-cfg['lambda']*mm.cost/cfg['cost_reference'],stage+': utility differs')
        reference_mean=results['overview'].set_index(['scenario','method'])
        defaults=mm[mm.variant.eq('default')].set_index(['scenario','method'])
        close(defaults.loc[reference_mean.index,list(METRICS)],reference_mean[list(METRICS)],stage+': default differs from E1')
        grid(spread,['scenario','variant','seed','method','metric'],
            ((s,v,d,m,k) for s in SCENARIOS for v in names for d in seeds[s] for m in METHODS for k in METRICS),stage+' dialogue means')
        base._finite(spread,['mean','std','minimum','maximum','algorithm_seed_count'],stage+' spread')
        require(spread['std'].ge(0).all() and (spread.minimum<=spread['mean']+1e-12).all()
            and (spread.maximum>=spread['mean']-1e-12).all(),stage+': invalid spread')
        means=mm.set_index(['scenario','variant','method'])
        for (s,v,m,k),g in spread.groupby(['scenario','variant','method','metric']):
            close(g['mean'].mean(),means.loc[(s,v,m),k],stage+': dialogue/method mean differs')
        dm=spread.set_index(['scenario','variant','seed','method','metric'])['mean']
        ekeys=['scenario','variant','method','metric']
        grid(effects,ekeys,itertools.product(SCENARIOS,names[1:],METHODS,METRICS),stage+' effects')
        grid(pairs,ekeys+['seed'],((s,v,m,k,d) for s in SCENARIOS for v in names[1:] for m in METHODS for k in METRICS for d in seeds[s]),stage+' pairs')
        base._intervals(effects,n,stage+' effects')
        require(effects.n_total.eq(n).all() and effects.status.eq('ok').all() and pairs.observed.eq(True).all(),stage+': missing observations')
        require(effects.pairing.eq('common_seed_environment_draws' if stage=='E7' else 'same_dialogue').all(),stage+': pairing semantics differ')
        for f in (effects,pairs):
            wanted=np.where(f.variant.str.startswith('without_'),'default_minus_variant','variant_minus_default')
            require((f.direction==wanted).all(),stage+': effect direction differs')
        for r in pairs.itertuples():
            sign=-1 if r.variant.startswith('without_') else 1
            close(r.difference,sign*(dm.loc[(r.scenario,r.variant,r.seed,r.method,r.metric)]-
                dm.loc[(r.scenario,'default',r.seed,r.method,r.metric)]),stage+': paired value differs')
        paired_means=pairs.groupby(ekeys).difference.mean()
        for r in effects.itertuples():
            close(r.effect,paired_means.loc[(r.scenario,r.variant,r.method,r.metric)],stage+': paired mean differs')
        for spec,record in zip(specs,run['variants']):
            v=spec['id']; alg=spec['config'].get('algorithm_seeds',cfg['algorithm_seeds'])
            require(record['dialogues']==2*n and record['algorithm_seeds']==alg
                and record['replay']==2*n*cfg['T']*len(METHODS)*len(alg),stage+': execution counts differ')
            require(mm[mm.variant.eq(v)].algorithm_seed_count.eq(len(alg)).all()
                and spread[spread.variant.eq(v)].algorithm_seed_count.eq(len(alg)).all(),stage+': algorithm seed counts differ')
            diag=diagnostics[diagnostics.variant.eq(v)]
            keys=['scenario','seed','method','alg_seed','arm']
            grid(diag,keys,((s,d,m,a,arm) for s in SCENARIOS for d in seeds[s] for m in METHODS for a in alg for arm in METHODS[:4]),stage+' diagnostics')
            base._finite(diag,['selected_count','selected_share','refit_count','prior_precision','refit_every'],stage+' diagnostics')
            require(diag.selected_count.ge(0).all() and diag.refit_count.ge(0).all()
                and (diag.selected_count%1).eq(0).all() and (diag.refit_count%1).eq(0).all(),stage+': invalid counts')
            close(diag.groupby(keys[:-1]).selected_count.sum(),cfg['T'],stage+': selection total differs')
            close(diag.selected_share,diag.selected_count/cfg['T'],stage+': selection denominator differs')
            require(diag.prior_precision.eq(spec['config'].get('prior_precision',cfg['prior_precision'])).all()
                and diag.refit_every.eq(spec['config'].get('refit_every',cfg['refit_every'])).all(),stage+': selector parameters differ')
        output[stage]=tables
    aliases={}
    for stage in ('E5','E5d'):
        f=pd.read_csv(root/(stage+'_alias_variant_effects.csv'))
        variants=VARIANTS[stage]
        keys=['scenario','method','question_alias','evidence_alias','qtype','variant','metric']
        grid(f,keys,itertools.product(SCENARIOS,['LaplaceCTS','resolved_tfidf'],[False,True],[False,True],
            ['recent','historical'],variants,METRICS),stage+' alias groups')
        base._intervals(f,n,stage+' alias intervals')
        require(f.n_total.eq(n).all() and f.status.eq('ok').all() and f.pairing.eq('same_dialogue').all(),stage+': alias sample sizes differ')
        require((f.direction==np.where(f.variant.str.startswith('without_'),'default_minus_variant','variant_minus_default')).all(),stage+': alias direction differs')
        aliases[stage]=f
    return dict(stages=output,aliases=aliases)


def figure_tables(results):
    data=results['extensions']; stages=data['stages']
    effects=pd.concat([v['variant_effects'] for v in stages.values()],ignore_index=True)
    e5=effects[effects.stage.isin(['E5','E5d']) & effects.method.isin(['LaplaceCTS','resolved_tfidf']) & effects.metric.eq('utility')].copy()
    # Present every intervention in the same direction, including CI endpoints.
    for f in (e5,):
        reverse=f.direction.eq('default_minus_variant')
        original=f.loc[reverse,['effect','low','high']].copy()
        f.loc[reverse,'effect']=-original.effect
        f.loc[reverse,'low']=-original.high
        f.loc[reverse,'high']=-original.low
        f['display_direction']='variant_minus_default'
    aliases=data['aliases']['E5'].query("variant == 'without_normalize_aliases' and metric == 'utility'").copy()
    spread=stages['E5']['algorithm_seed_spread']
    random=spread[spread.variant.isin(['default','algorithm_seeds_5']) & spread.method.isin(['TS','LaplaceCTS']) & spread.metric.eq('utility')].copy()
    e6=effects.query("stage == 'E6' and method == 'LaplaceCTS' and metric == 'utility'").copy()
    diag=stages['E6']['selector_diagnostics'].query("method == 'LaplaceCTS'")
    fits=diag.groupby(['scenario','variant','seed','alg_seed']).refit_count.sum().groupby(['scenario','variant','seed']).mean().reset_index()
    util=stages['E6']['algorithm_seed_spread'].query("method == 'LaplaceCTS' and metric == 'utility'")
    fits=fits.merge(util[['scenario','variant','seed','mean']],on=['scenario','variant','seed'],validate='one_to_one').rename(columns={'mean':'utility'})
    e7=effects.query("stage == 'E7' and method == 'LaplaceCTS' and metric == 'utility'").copy()
    means=stages['E7']['method_metrics'].set_index(['scenario','variant','method'])
    relative=[]
    for s,v in itertools.product(SCENARIOS,['default',*VARIANTS['E7']]):
        for reference in (results['baselines'][s],'TS','RuleRouter'):
            relative.append(dict(scenario=s,variant=v,reference=reference,
                difference=means.loc[(s,v,'LaplaceCTS'),'utility']-means.loc[(s,v,reference),'utility'],
                n=results['config']['n_dev_per_scenario']))
    return dict(E5_effects=e5.reset_index(drop=True),E5_aliases=aliases.reset_index(drop=True),
        E5_randomness=random.reset_index(drop=True),E6_effects=e6.reset_index(drop=True),E6_refits=fits,
        E7_effects=e7.reset_index(drop=True),E7_relative=pd.DataFrame(relative))


def forest(frame,title,order,methods=('LaplaceCTS',),direction='Variant minus default utility',environment_pairing=False):
    fig,axes=plt.subplots(len(methods),2,figsize=(14,4.7*len(methods)),squeeze=False)
    for row,method in enumerate(methods):
        for col,scenario in enumerate(SCENARIOS):
            ax=axes[row,col]; f=frame[(frame.method==method)&(frame.scenario==scenario)].set_index('variant').loc[order]
            y=np.arange(len(f))
            ax.hlines(y,f.low,f.high,color=base.COLORS['cts_vs_fixed'],lw=2)
            ax.scatter(f.effect,y,color=base.COLORS['cts_vs_fixed'],s=28,zorder=3)
            ax.axvline(0,color='#64748B',ls=':',lw=1)
            ax.set_yticks(y,[LABELS[v] for v in order],fontsize=9)
            ax.invert_yaxis(); ax.set_title(f'{scenario} / {method}',loc='left')
            ax.set_xlabel(direction); ax.spines[['top','right']].set_visible(False)
    fig.suptitle(title,fontsize=17,x=.03,ha='left')
    fig.tight_layout(rect=(0,.08,1,.94))
    pairing = ('Paired by common seed draws; histories can differ.' if environment_pairing else 'Paired on the same development dialogues.')
    fig.text(.03,.025,'Published development summaries | n=3 per scenario | Exploratory 95% intervals. Separate panel scales.\n'
        + pairing + ' Historical raw histories have not been independently checked.',fontsize=9)
    return fig


def build_figures(results):
    tables=figure_tables(results); figures={}
    figures['E5_effects']=forest(tables['E5_effects'],'E5: retrieval interventions and algorithm randomness',
        VARIANTS['E5']+VARIANTS['E5d'],('LaplaceCTS','resolved_tfidf'))
    figures['E6_effects']=forest(tables['E6_effects'],'E6: prior precision and refit sensitivity',VARIANTS['E6'])
    figures['E7_effects']=forest(tables['E7_effects'],'E7: changes in the synthetic environment',VARIANTS['E7'],environment_pairing=True)
    f=tables['E5_aliases']; fig,axes=plt.subplots(2,2,figsize=(13,9))
    for ax,(method,s) in zip(axes.flat,itertools.product(['LaplaceCTS','resolved_tfidf'],SCENARIOS)):
        part=f[(f.method==method)&(f.scenario==s)].sort_values(['qtype','question_alias','evidence_alias'])
        y=np.arange(len(part)); ax.hlines(y,part.low,part.high,color='#2166AC',lw=2);ax.scatter(part.effect,y,color='#2166AC')
        ax.axvline(0,color='#64748B',ls=':'); ax.set_yticks(y,[f'{r.qtype}: Q={int(r.question_alias)}, E={int(r.evidence_alias)}' for r in part.itertuples()],fontsize=9)
        ax.invert_yaxis();ax.set_title(f'{s} / {method}',loc='left');ax.set_xlabel('Full minus no normalization: utility')
    fig.suptitle('E5: alias normalization by query and evidence wording',fontsize=16)
    fig.tight_layout(rect=(0,.08,1,.94));fig.text(.03,.02,'Q/E: 1 = alias, 0 = canonical wording. Published exploratory 95% intervals; n=3 per subgroup.\n'
        'Subgroup intervals are not multiplicity-adjusted; no independent raw-subgroup recomputation.',fontsize=9)
    figures['E5_aliases']=fig
    fig,axes=plt.subplots(1,2,figsize=(11,5))
    for ax,s in zip(axes,SCENARIOS):
        for i,method in enumerate(['TS','LaplaceCTS']):
            for j,v in enumerate(['default','algorithm_seeds_5']):
                part=tables['E5_randomness'].query('scenario == @s and method == @method and variant == @v').sort_values('seed')
                x=i*3+j;ax.scatter(np.full(len(part),x),part['std'],color=('#2166AC','#C66B20')[j],s=32)
                ax.hlines(part['std'].mean(),x-.22,x+.22,color='black',lw=2)
        ax.set_xticks([0,1,3,4],['TS: R=2','TS: R=5','CTS: R=2','CTS: R=5']);ax.set_title(s);ax.set_ylabel('Within-dialogue utility SD')
    fig.suptitle('E5: algorithm-seed variability');fig.tight_layout(rect=(0,.12,1,.92))
    fig.text(.03,.035,'Published development; n=3 per scenario. Each dot is one dialogue; black bars are dialogue means of SD.\n'
        'R=2 and R=5 overlap and do not increase independent n. Descriptive SDs, not confidence intervals; separate panel scales.',fontsize=9)
    figures['E5_randomness']=fig
    fig,axes=plt.subplots(1,2,figsize=(13,5.7))
    for ax,s in zip(axes,SCENARIOS):
        for v,g in tables['E6_refits'].query('scenario == @s').groupby('variant',sort=False):
            ax.scatter(g.refit_count,g.utility,s=30,alpha=.7,label=LABELS[v]);ax.scatter([g.refit_count.mean()],[g.utility.mean()],marker='x',color='black',s=42)
        ax.set_title(s);ax.set_xlabel('Total arm refits per trajectory (seed-averaged)');ax.set_ylabel('Dialogue mean utility')
    handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.065),ncol=3,frameon=False)
    fig.suptitle('E6: fitting workload and utility');fig.tight_layout(rect=(0,.22,1,.92))
    fig.text(.025,.02,'Published development; n=3 per scenario. Dots: dialogues; crosses: means; separate panel scales.\nRefit counts measure workload, not elapsed time or service latency.',fontsize=9)
    figures['E6_refits']=fig
    fig,axes=plt.subplots(1,2,figsize=(12.5,8.5)); all_values=tables['E7_relative'].difference
    scale=max(abs(all_values.min()),abs(all_values.max()))
    for ax,s in zip(axes,SCENARIOS):
        part=tables['E7_relative'].query('scenario == @s'); refs=[results['baselines'][s],'TS','RuleRouter']
        order=['default',*VARIANTS['E7']];matrix=part.pivot(index='variant',columns='reference',values='difference').loc[order,refs]
        im=ax.imshow(matrix,cmap='RdBu',vmin=-scale,vmax=scale,aspect='auto')
        ax.set_xticks(range(3),['Fixed','TS','RuleRouter']);ax.set_yticks(range(len(order)),[LABELS[v] for v in order],fontsize=8.5);ax.set_title(s)
        for (y,x),value in np.ndenumerate(matrix.to_numpy()):
            ax.text(x,y,f'{value:+.3f}',ha='center',va='center',fontsize=8,color='white' if abs(value)>.65*scale else '#172B3A')
    fig.suptitle('E7: CTS minus each reference within the same environment',fontsize=15)
    fig.tight_layout(rect=(0,.10,.92,.94));fig.colorbar(im,cax=fig.add_axes([.94,.20,.015,.60]),label='Mean utility difference')
    fig.text(.03,.025,'Descriptive dialogue means; n=3 per scenario. Each environment retains the default development-selected fixed arm.\n'
        'An increase in absolute utility alone does not establish a larger advantage over other methods.',fontsize=9)
    figures['E7_relative']=fig
    return figures,tables
