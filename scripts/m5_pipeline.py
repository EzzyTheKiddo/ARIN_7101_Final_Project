"""Unified M5 entry point: published E1-E7, raw development/demo/formal, raw E2."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import platform
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

if __package__:
    from . import m5_visuals as published
    from . import m5_extensions as extensions
    from . import m5_raw as raw
    from . import m5_query_selection as query
    from . import m5_results as compact
    from . import m5_results_figures as compact_figures
else:
    import m5_visuals as published
    import m5_extensions as extensions
    import m5_raw as raw
    import m5_query_selection as query
    import m5_results as compact
    import m5_results_figures as compact_figures

ROOT=Path(__file__).resolve().parents[1]
require=query.require
CODE_FILES=['m5_pipeline.py','m5_visuals.py','m5_sensitivity.py','m5_extensions.py','m5_raw.py',
    'm5_query_selection.py','m5_results.py','m5_results_figures.py','m4_analysis.py','m4_temporal.py','m4_protocol.py']


def load_verified_run(run_dir):
    """Read one explicitly named source. No latest-directory inference or writes."""
    source=Path(run_dir).resolve()
    if source.is_file():
        return compact.load_results(source)
    if (source/'artifact_manifest.json').is_file():
        result=published.load_verified_run(source)
        result['extensions']=extensions.load_extensions(result)
    else:
        manifest=query.read_json(source/'manifest.json')
        if manifest.get('experiment')=='E2':
            result=query.load_verified_e2(source)
            result.update(source_dir=str(source),source_kind='raw_e2',mode='development',
                execution_commit=result['baseline_manifest'].get('base_commit'),raw_trajectories_verified=True)
        else:
            result=raw.load_raw_run(source)
    return result


def raw_figure_tables(results):
    t=results['tables']
    groups=pd.concat([t['phase_effects'].rename(columns={'phase':'group'}).assign(dimension='phase'),
        t['query_effects'].rename(columns={'qtype':'group'}).assign(dimension='qtype')],ignore_index=True)
    return dict(Raw_overview=t['overview'].copy(),Raw_effects=t['effects'].copy(),
        Raw_decomposition=t['decomposition'].copy(),Raw_selection=t['selection'].query("method in ['TS','LaplaceCTS','RuleRouter']").reset_index(drop=True),
        Raw_temporal=t['cumulative_effects'].copy(),Raw_groups=groups.query("metric == 'utility'").reset_index(drop=True))


def expected_tables(results):
    if results['source_kind']=='compact_results':
        return {k:v.copy() for k,v in results['tables'].items()}
    if results['source_kind']=='published_summary':
        return {**published._figure_tables(results),**extensions.figure_tables(results)}
    if results['source_kind']=='raw_e2':
        return {'E2_query_selection':results['tables']['figure_E2_query_selection'].copy()}
    return raw_figure_tables(results)


def finish_raw(fig,results,title,note):
    fig.suptitle(title,fontsize=16,x=.035,ha='left',y=.985)
    fig.text(.035,.915,f'{results["mode"].upper()} SOURCE / HUMAN REVIEW PENDING | n={results["n"]} dialogues per scenario; '
        f'{results["config"]["T"]} questions each; algorithm seeds averaged within dialogue',fontsize=9,color='#475569',va='top')
    fig.tight_layout(rect=(0,.11,1,.90))
    fig.text(.035,.025,note,fontsize=9,color='#475569')


def build_raw_figures(results):
    tables=raw_figure_tables(results); figures={}; cfg=results['config']; scenes=raw.SCENARIOS
    fig,axes=plt.subplots(1,2,figsize=(13,5.5))
    for ax,s in zip(axes,scenes):
        f=tables['Raw_overview'].query('scenario == @s').set_index('method').loc[list(raw.METHODS)]
        cells=[[f'{r.y*100:.2f}',f'{r.cost:.2f}',f'{r.utility:.4f}',f'{r.coverage*100:.2f}',f'{r.outdated*100:.2f}'] for r in f.itertuples()]
        ax.axis('off');ax.set_title(s,loc='left')
        tab=ax.table(cellText=cells,rowLabels=list(f.index),colLabels=['Acc. %','Input length','Utility','Coverage %','Old value %'],loc='center',cellLoc='right')
        tab.auto_set_font_size(False);tab.set_fontsize(8.2);tab.scale(1,1.8)
    finish_raw(fig,results,'Seven-method evaluation','Input length is a complete-input proxy, not token/API cost. Percentages and utility have different units.')
    figures['Raw_overview']=fig
    fig,axes=plt.subplots(1,2,figsize=(11,5.5))
    for ax,s in zip(axes,scenes):
        f=tables['Raw_effects'].query('scenario == @s').set_index('comparison').loc[list(published.COMPARISONS)]
        y=np.arange(3);ax.hlines(y,f.low,f.high,lw=3,color='#2166AC');ax.scatter(f.effect,y,color='#2166AC',zorder=3)
        ax.hlines(0,f.iloc[0].family_low,f.iloc[0].family_high,lw=1,color='#172B3A')
        ax.axvline(0,color='#64748B',ls=':');ax.set_yticks(y,['CTS - fixed','CTS - TS','CTS - RuleRouter']);ax.invert_yaxis();ax.set_title(s);ax.set_xlabel('Paired mean utility difference')
    finish_raw(fig,results,'Paired utility effects','Thick: 95% intervals. Thin fixed-reference interval: 97.5% (two primary scenarios).\nCTS-TS and CTS-RuleRouter are exploratory. Development/demo comparisons remain exploratory.')
    figures['Raw_effects']=fig
    fig,axes=plt.subplots(1,2,figsize=(12,5.5))
    for ax,s in zip(axes,scenes):
        f=tables['Raw_decomposition'].query('scenario == @s').set_index('comparison').loc[list(published.COMPARISONS)]
        x=np.arange(3);ax.bar(x-.18,f.accuracy_component,width=.36,label='Accuracy component',color='#2166AC');ax.bar(x+.18,f.cost_component,width=.36,label='Cost contribution',color='#C66B20');ax.scatter(x,f.delta_utility,color='#172B3A',label='Total utility',zorder=3)
        ax.axhline(0,color='#64748B',lw=.7);ax.set_xticks(x,['vs fixed','vs TS','vs RuleRouter']);ax.set_title(s);ax.set_ylabel('Contribution in utility units')
    axes[0].legend(fontsize=8)
    finish_raw(fig,results,'Accuracy and cost contributions to the utility difference',f'Delta U = delta accuracy - {cfg["lambda"]} x delta input length / {cfg["cost_reference"]}.\nMean decomposition only. Interval endpoints cannot be decomposed by subtraction.')
    figures['Raw_decomposition']=fig
    fig,axes=plt.subplots(2,2,figsize=(12,7))
    for ax,(s,qtype) in zip(axes.flat,itertools_product(scenes,query.QTYPES)):
        f=tables['Raw_selection'].query('scenario == @s and qtype == @qtype').set_index(['method','arm'])
        methods=['TS','LaplaceCTS','RuleRouter']; left=np.zeros(3)
        for arm,color in zip(raw.ARMS,query.COLORS):
            widths=np.array([f.loc[(m,arm),'share_percent'] for m in methods]);ax.barh(range(3),widths,left=left,color=color,label=arm);left+=np.nan_to_num(widths)
        ax.set_yticks(range(3),methods);ax.invert_yaxis();ax.set_xlim(0,100);ax.set_xlabel('Conditional arm share (%)')
        row=f.iloc[0];ax.set_title(f'{s} / {qtype}; n={int(row.n)}, questions={int(row.n_questions)}',fontsize=10)
    handles,labels=axes[0,0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.07),ncol=4,frameon=False)
    finish_raw(fig,results,'Arm selection by question type','Valid dialogues are equally weighted; absent query strata are excluded. Descriptive shares; no confidence intervals.')
    figures['Raw_selection']=fig
    fig,axes=plt.subplots(1,2,figsize=(12,5.5))
    for ax,s in zip(axes,scenes):
        for comp in published.COMPARISONS:
            f=tables['Raw_temporal'].query('scenario == @s and comparison == @comp').sort_values('t')
            color=published.COLORS[comp];ax.plot(f.t+1,f.effect,color=color,label=published.LABELS[comp]);ax.fill_between(f.t+1,f.low,f.high,color=color,alpha=.15)
        ax.axhline(0,color='#64748B',lw=.7);ax.axvline(cfg['T']//2,color='#64748B',ls=':');ax.set_title(s);ax.set_xlabel('Completed questions');ax.set_ylabel('Cumulative paired utility difference')
    axes[0].legend(fontsize=9)
    finish_raw(fig,results,'CTS cumulative utility relative to each reference','Exploratory pointwise 95% intervals, not simultaneous bands. Separate panel scales.\nCumulative fixed-reference differences are not theoretical regret.')
    figures['Raw_temporal']=fig
    fig,axes=plt.subplots(2,2,figsize=(12,8))
    for ax,(dimension,s) in zip(axes.flat,itertools_product(['phase','qtype'],scenes)):
        f=tables['Raw_groups'].query('scenario == @s and dimension == @dimension')
        levels=['pre','post'] if dimension=='phase' else ['recent','historical']
        for j,comp in enumerate(published.COMPARISONS):
            group=f[f.comparison.eq(comp)].set_index('group').loc[levels];y=np.arange(2)+j*.18
            ax.hlines(y,group.low,group.high,color=published.COLORS[comp],lw=2);ax.scatter(group.effect,y,color=published.COLORS[comp],label=published.LABELS[comp],s=25)
        ax.axvline(0,color='#64748B',ls=':');ax.set_yticks(np.arange(2)+.18,levels);ax.invert_yaxis();ax.set_title(f'{s} / {dimension}');ax.set_xlabel('CTS minus reference: utility')
    axes[0,0].legend(fontsize=8)
    finish_raw(fig,results,'Phase and query-type comparisons','Exploratory subgroup 95% intervals; missing strata retain their observed dialogue counts in CSV.\nDifferences between phases do not isolate a causal switching effect.')
    figures['Raw_groups']=fig
    return figures,tables


def itertools_product(a,b):
    return [(x,y) for x in a for y in b]


def build_figures(results,cfg):
    require(cfg==results['config'],'Plot configuration differs from verified source')
    if results['source_kind']=='compact_results':
        return compact_figures.build_figures(results)
    if results['source_kind']=='published_summary':
        figures,tables=published.build_figures(results,cfg)
        extra,extra_tables=extensions.build_figures(results)
        return {**figures,**extra},{**tables,**extra_tables}
    if results['source_kind']=='raw_e2':
        tables=expected_tables(results)
        return {'E2_query_selection':query.build_figure(tables['E2_query_selection'])},tables
    return build_raw_figures(results)


def extensions_report(results):
    narrative = '''# E5–E7 开发图表说明

本批来自已发布开发汇总，每场景 3 条已见对话。清单哈希、完整配置网格、对话均值、配对差及效应均值已核对。区间沿用发布值；尚未取得历史原始轨迹，未独立重算这些区间。

## E5：检索构造与算法随机性

[E5 效应表](../tables/figure_E5_effects.csv)同时展示 CTS 和 resolved_tfidf，区分单臂变化和选择器的总体响应。为统一阅读方向，图中全部使用“变体减默认”；组件消融的原方向为“完整减消融”，因此同时取反均值，并交换、取反区间端点。候选数、三个组件、算法种子数量及预算设置均保留。

[E5 别名分组](../tables/figure_E5_aliases.csv)保留“完整减无归一化”的方向，分别展示问题和证据是否使用别名，以及近期题、历史题。收益方向随子组改变，不能用总体均值概括全部子组。该图使用已发布子组区间，未作统一多重比较校正。其余 E5/E5d 子组结果完整保存在支持表。

[算法随机性](../tables/figure_E5_randomness.csv)的每个点是一条对话内算法种子效用的标准差，黑线是这些标准差的对话均值。R=2 与 R=5 的种子有重叠；增加算法种子不增加独立对话数，标准差也不是置信区间。

## E6：先验与更新频率

[E6 效应表](../tables/figure_E6_effects.csv)分别比较先验精度和重拟合间隔。重拟合间隔按每个臂累计收到的已选反馈计数，不是全局题号。每次只改变一个参数，不能据此推断两个有利设置联合使用时的效果。图中保留负向效应和跨零区间。

[拟合次数与效用](../tables/figure_E6_refits.csv)先对各臂拟合次数求和，再在对话内平均算法种子。点表示对话，黑叉表示场景均值。拟合次数描述计算工作量，不能直接换算成真实服务时延。

## E7：环境变化

[E7 效应表](../tables/figure_E7_effects.csv)保留全部十个环境变体，方向为变体减默认。每个设置重新生成了对话，配对依据是预先共用的 seed；同 seed 不保证事实历史完全相同，因此差异反映整个生成设置的影响。

[同环境方法比较](../tables/figure_E7_relative.csv)展示每个环境中 CTS 相对固定参照、TS 和 RuleRouter 的平均效用差。固定参照沿用默认开发集选择，未根据新环境结果重新挑选。环境中绝对效用增加，不等于 CTS 相对其他方法的优势增加。此图只展示均值，没有置信区间。

## 来源与复核

全部支持表、实际制图代码与哈希见 figure_manifest.json。开发结果用于解释和检查研究机制，不能替代独立正式评估。代码、测试与文字由 Codex 协助完成；文字按 academic-humanizer 的证据和措辞要求审阅。Fang Ruiyu 与相关组员仍需复核图型、统计口径及解释。
'''


    tables = extensions.figure_tables(results)
    rows = ['','## 已发布数值与逐项观察','',
        '以下数值直接取自各图 CSV，保留六位小数；完整精度与区间见链接。差值均为变体减默认。', '',
        '### E5：两个方法的响应','',
        '| 变体 | stable CTS | abrupt CTS | stable resolved_tfidf | abrupt resolved_tfidf |',
        '|---|---:|---:|---:|---:|']
    f = tables['E5_effects'].set_index(['variant','scenario','method'])
    for variant in extensions.VARIANTS['E5'] + extensions.VARIANTS['E5d']:
        values = [f.loc[(variant,scene,method),'effect'] for method in ('LaplaceCTS','resolved_tfidf') for scene in raw.SCENARIOS]
        rows.append('| '+extensions.LABELS[variant]+' | '+' | '.join(f'{v:+.6f}' for v in values)+' |')
    rows += ['', '在这批开发对话中，去掉代词消解或焦点保留后，resolved_tfidf 的效用下降幅度大于 CTS。单个检索臂与选择器的变化不能混为一谈；是否由选臂补偿造成，还需历史逐题轨迹核对。预算增至 512 时，相对默认预算的效用差均值及其区间均为零，但不能据此推断其他长度或环境中预算总是无效。', '',
        '### E6：参数变化与计算工作量','',
        '| 变体 | stable 效用差 [95% 区间] | abrupt 效用差 [95% 区间] |', '|---|---|---|']
    f = tables['E6_effects'].set_index(['variant','scenario'])
    for variant in extensions.VARIANTS['E6']:
        cells=[]
        for scene in raw.SCENARIOS:
            r=f.loc[(variant,scene)]
            cells.append(f'{r.effect:+.6f} [{r.low:+.6f}, {r.high:+.6f}]')
        rows.append('| '+extensions.LABELS[variant]+' | '+' | '.join(cells)+' |')
    fits=tables['E6_refits'].groupby(['variant','scenario']).refit_count.mean()
    rows += ['', f"stable 场景中，默认、每个臂每次反馈重拟合、每个臂每 10 次反馈重拟合的平均拟合次数分别为 {fits.loc[('default','stable')]:.3f}、{fits.loc[('refit_1','stable')]:.3f}、{fits.loc[('refit_10','stable')]:.3f}。更频繁拟合在本批数据中提高了平均效用，也增加了拟合次数。参数已在开发数据上比较，不能把这些结果当作独立验证集上的调参收益。", '',
        '### E7：绝对效用与相对优势','',
        '| 环境变体 | stable 效用差 [95% 区间] | abrupt 效用差 [95% 区间] |','|---|---|---|']
    f = tables['E7_effects'].set_index(['variant','scenario'])
    for variant in extensions.VARIANTS['E7']:
        cells=[]
        for scene in raw.SCENARIOS:
            r=f.loc[(variant,scene)]
            cells.append(f'{r.effect:+.6f} [{r.low:+.6f}, {r.high:+.6f}]')
        rows.append('| '+extensions.LABELS[variant]+' | '+' | '.join(cells)+' |')
    r=tables['E7_relative'].set_index(['scenario','variant','reference'])
    rows += ['', f"abrupt 场景中，项目数为 3 时 CTS 的绝对效用比默认低，但对 RuleRouter 的平均效用差为 {r.loc[('abrupt','n_projects_3','RuleRouter'),'difference']:+.6f}；默认环境下该差值为 {r.loc[('abrupt','default','RuleRouter'),'difference']:+.6f}。因此，绝对效用和相对方法优势需要分别解读。两个近期题概率变体只作用于 abrupt 的后半段，stable 的零变化与该设计一致。", '',
        '这些表使用同一批已见开发种子，不能把多个设置或子组当作新的独立样本。逐图数字已由代码核对；研究解释与个人贡献仍待 Fang Ruiyu 及组员复核。','']
    return narrative + '\n'.join(rows)


def raw_observations(results):
    """Connect each raw figure to its actual values and interpretation limits."""
    t=results['tables'];overview=t['overview'].set_index(['scenario','method'])
    rows=['','## 各图的数值观察','',
        '### 总体表现与效用分解','',
        '下面以开发集预选固定臂为参照。准确率差以百分点表示，成本差使用完整输入长度代理；效用分量保持原单位。', '',
        '| 场景 | 固定参照 | CTS 准确率 | 参照准确率 | 准确率差（百分点） | 输入长度差 | 成本分量 | 效用差 |',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for r in t['decomposition'].query("comparison == 'cts_vs_fixed'").itertuples():
        cts=overview.loc[(r.scenario,'LaplaceCTS')];reference=overview.loc[(r.scenario,r.reference)]
        rows.append(f'| {r.scenario} | {r.reference} | {100*cts.y:.3f}% | {100*reference.y:.3f}% | {100*r.delta_y:+.6f} | {r.delta_cost:+.6f} | {r.cost_component:+.6f} | {r.delta_utility:+.6f} |')
    rows += ['', '数值对应[七方法表](../tables/figure_Raw_overview.csv)、[配对效应图](../tables/figure_Raw_effects.csv)和[效用分解](../tables/figure_Raw_decomposition.csv)。准确率差除以 100 后，加上成本分量，得到平均效用差。该恒等式不能用于拆分区间端点；对固定参照的结果也不能代表对所有方法的优势。', '',
        '### 题型与选臂','',
        '| 场景 | 题型 | CTS 选择短窗（%） | CTS 选择消解检索（%） | 有效对话 |',
        '|---|---|---:|---:|---:|']
    selection=t['selection'].query("method == 'LaplaceCTS'")
    for (scene,qtype),g in selection.groupby(['scenario','qtype'],sort=False):
        arms=g.set_index('arm')
        rows.append(f"| {scene} | {qtype} | {arms.loc['recent_short','share_percent']:.3f} | {arms.loc['resolved_tfidf','share_percent']:.3f} | {int(arms.iloc[0]['n'])} |")
    rows += ['', '[题型选臂图](../tables/figure_Raw_selection.csv)保留四个臂及 TS、CTS、RuleRouter。上表列出 CTS 的两种主要选择，便于比较同一策略对两类题的响应；比例本身不能说明回答是否正确，也不能独立解释效用差的原因。', '',
        '### 过程与分层','',
        '| 场景 | 参照 | 最终累计效用差 | 前半段均值差 | 后半段均值差 | 近期题均值差 | 历史题均值差 |',
        '|---|---|---:|---:|---:|---:|---:|']
    phases=t['phase_effects'].query("metric == 'utility'").set_index(['scenario','comparison','phase'])
    queries=t['query_effects'].query("metric == 'utility'").set_index(['scenario','comparison','qtype'])
    cumulative = t['cumulative_effects']
    final_rows = cumulative.loc[cumulative['t'].eq(results['config']['T'] - 1)]
    for r in final_rows.itertuples():
        values=[r.effect]+[phases.loc[(r.scenario,r.comparison,k),'effect'] for k in ['pre','post']]+[queries.loc[(r.scenario,r.comparison,k),'effect'] for k in ['recent','historical']]
        rows.append('| '+r.scenario+' | '+r.reference+' | '+' | '.join(f'{v:+.6f}' for v in values)+' |')
    rows += ['', '对应[累计过程](../tables/figure_Raw_temporal.csv)与[阶段和题型分层](../tables/figure_Raw_groups.csv)。累计差保留完整过程，分层均值区分阶段和题型。由于历史长度、学习状态及题型构成同时变化，前后差异不单独识别需求切换的因果效果；全部区间见各图 CSV。', '']
    return rows


def raw_report(results):
    mode=results['mode']; t=results['tables']
    rows=['# M5：完整归档核验与图表','',f'来源模式：`{mode}`；运行编号：`{results["manifest"]["run_id"]}`。每场景 {results["n"]} 条对话，每条 {results["config"]["T"]} 题。','',
        '## 已核验内容','',
        '逐文件哈希、声明的对话/算法种子、完整四臂和回放网格、题型元数据、效用公式均已检查。基线从开发表复算；先按算法种子汇总题目，再在对话内平均，最后按对话等权统计。',
        ('主效应与 TS 对固定参照的 95% 区间、主比较的 97.5% 区间，按归档配置重新计算。' + ('与归档区间表核对一致。' if results['archived_intervals_verified'] else '该开发基准没有归档区间表，因此新增区间未与历史区间对账。') + 'CTS 对 TS/RuleRouter、过程和子组分析使用项目已有统计函数，作为探索性补充；未执行归档中的代码。'),'',
        '## 图表与结论边界','',
        '| 图表 | 观察的问题 |','|---|---|',
        '| Raw_overview | 七方法五指标，保留准确率、成本与效用的取舍 |',
        '| Raw_effects | CTS 对固定参照、TS、RuleRouter 的配对差与区间 |',
        '| Raw_decomposition | 准确率分量与成本分量如何组成效用差 |',
        '| Raw_selection | 近期题与历史题中 TS、CTS、RuleRouter 的选臂分布 |',
        '| Raw_temporal | 配对效用差随对话推进的累计变化 |',
        '| Raw_groups | 前后阶段及两类题型的分层比较 |','']
    rows += raw_observations(results)
    rows += ['', '## 配对效应与区间', '']
    for s in raw.SCENARIOS:
        f=t['effects'][t['effects'].scenario.eq(s)]
        for r in f.itertuples():
            rows.append(f'- {s}，{r.comparison}：效用差 {r.effect:+.6f}，95% 区间 [{r.low:+.6f}, {r.high:+.6f}]。')
    rows+=['','完整精度见 tables 目录。负值、跨零区间与缺失子组按实际数据保留；逐点区间不是同时置信带。输入成本为长度代理。阶段差异不能单独归因于需求切换。','',
        '## 具体案例','',
        '[案例记录](../audit/cases.json)在相应结果存在时，按场景、题型各选取排序后的首个 CTS 成功和失败，记录 seed、题号、算法种子、选臂、公开历史前缀及已归档答案依据。该规则用于可追踪地展示实例，不代表成功率或典型程度；每例仍需成员核对。','',
        '## 验收状态','',
        '正式来源的读取器核对冻结计划、源码、证据与技术快照。成员验收在归档后单独记录。development/demo 的比较均为探索性。',
        '代码、测试及文字初稿由 Codex 协助生成，文字按 academic-humanizer 规范审阅。技术检查通过与人工签收分别记录；未代填批准或验收结论。','']
    return '\n'.join(rows)


def export_visual_evidence(figures,figure_tables,source_run,render_id):
    require(bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',render_id)),'Invalid render ID')
    results=load_verified_run(source_run)
    if results['source_kind']=='compact_results':
        return compact_figures.export_visual_evidence(figures,figure_tables,source_run,render_id)
    expected=expected_tables(results)
    require(set(figures)==set(figure_tables)==set(expected),'Figure/table IDs differ')
    for name,frame in expected.items():
        pd.testing.assert_frame_equal(frame,figure_tables[name],check_exact=True)
    target=ROOT/'outputs'/results['mode']/render_id
    require(not target.resolve().is_relative_to(Path(source_run).resolve()),'Output cannot be inside source')
    target.mkdir(parents=True,exist_ok=False)
    for area in ('figures','tables','reports','config/code','audit'):(target/area).mkdir(parents=True)
    for name,fig in figures.items():
        for ext in ('png','svg'):fig.savefig(target/'figures'/f'{name}.{ext}',dpi=170,facecolor='white',bbox_inches='tight')
        figure_tables[name].to_csv(target/'tables'/f'figure_{name}.csv',index=False,lineterminator='\n')
    kind=results['source_kind']
    if kind=='published_summary':
        (target/'reports/figure_interpretations.md').write_text(published._interpretations(results),encoding='utf-8')
        results['post_pre'].to_csv(target/'tables/E3_post_pre_support.csv',index=False,encoding='utf-8',lineterminator='\n')
        published.sensitivity.export_support(results,target)
        (target/'reports/E5_E7_interpretations.md').write_text(extensions_report(results),encoding='utf-8')
        for stage,data in results['extensions']['stages'].items():
            for name,frame in data.items():frame.to_csv(target/'tables'/f'{stage}_{name}_support.csv',index=False)
        for stage,frame in results['extensions']['aliases'].items():frame.to_csv(target/'tables'/f'{stage}_alias_support.csv',index=False)
        manifest_name='artifact_manifest.json'
    else:
        for name,frame in results['tables'].items():frame.to_csv(target/'tables'/f'{name}_support.csv',index=False)
        report=(query.report_text(results) if kind=='raw_e2' else raw_report(results))
        (target/'reports/figure_interpretations.md').write_text(report,encoding='utf-8')
        if kind=='raw_archive':
            (target/'audit/cases.json').write_text(json.dumps(results['cases'],ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        manifest_name='manifest.json'
    for name in CODE_FILES:(target/'config/code'/name).write_bytes((Path(__file__).parent/name).read_bytes())
    (target/'config/source_manifest.json').write_bytes((Path(source_run)/manifest_name).read_bytes())
    (target/'config/plot_config.json').write_text(json.dumps(results['config'],indent=2),encoding='utf-8')
    cards=''.join(f'<section><h2>{name}</h2><img src="figures/{name}.png" alt="{name}"><p><a href="figures/{name}.svg">SVG</a> · <a href="tables/figure_{name}.csv">CSV</a></p></section>' for name in figures)
    links=''.join(f'<a href="reports/{p.name}">{html.escape(p.stem)}</a> · ' for p in sorted((target/'reports').glob('*.md')))
    page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>M5 图表交付</title>
<style>body{{font:16px/1.7 system-ui;max-width:1200px;margin:30px auto;padding:0 24px;color:#20344a;background:#f4f7fb}}section{{background:white;padding:20px;margin:20px 0}}img{{width:100%}}a{{color:#2166ac}}</style>
<h1>M5 图表交付</h1><p>数据阶段：{results['mode']}；来源类型：{kind}；运行来源：{html.escape(Path(source_run).name)}。人工复核待完成。</p><p>{links}<a href="reports/figure_manifest.json">来源清单</a></p>{cards}</html>'''
    (target/'index.html').write_text(page,encoding='utf-8')
    manifest=dict(schema_version='m5-unified-figures-v1',render_id=render_id,status='technical_checks_passed_human_review_pending',
        created_utc=datetime.now(timezone.utc).isoformat(),source_mode=results['mode'],source_kind=kind,
        source_run=str(Path(source_run).resolve()),source_manifest_sha256=results['manifest_sha256'],
        source_files_verified=results['verified_files'],execution_commit=results.get('execution_commit'),
        raw_trajectories_verified=results.get('raw_trajectories_verified',False),
        bootstrap_recomputed=results.get('bootstrap_recomputed',False),
        archived_intervals_verified=results.get('archived_intervals_verified',False),
        formal_content_binding_verified=results.get('formal_content_binding_verified',False),
        human_acceptance=False,figure_ids=list(figures),config=results['config'],
        environment=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,matplotlib=matplotlib.__version__),
        files={p.relative_to(target).as_posix():query.digest(p) for p in sorted(target.rglob('*')) if p.is_file()})
    (target/'reports/figure_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run',type=Path,required=True)
    parser.add_argument('--render-id',required=True)
    args=parser.parse_args()
    result=load_verified_run(args.source_run)
    figures,tables=build_figures(result,result['config'])
    try:
        print(export_visual_evidence(figures,tables,args.source_run,args.render_id))
    finally:
        for fig in figures.values():plt.close(fig)


if __name__=='__main__':main()
