#!/usr/bin/env python3
"""
生成 Sleep & Exposure Data Pipeline 流程图
使用 Graphviz
"""

from graphviz import Digraph

# 创建有向图
fig = Digraph('Sleep_Pipeline', format='png')

# 全局属性
fig.attr(rankdir='TB',  # 从上到下
         bgcolor='#E8F4F8',  # 浅蓝色背景
         fontname='Arial',
         fontsize='12',
         pad='0.5',
         nodesep='0.8',
         ranksep='0.8')

# 节点默认属性
fig.attr('node', 
         fontname='Arial Bold',
         fontsize='13',
         style='filled',
         penwidth='2')

# 边默认属性
fig.attr('edge',
         color='#2C5F7C',
         penwidth='3',
         arrowsize='1.2')

# ========================================================================
# 定义节点
# ========================================================================

# 标题（使用 label 属性）
fig.node('title', 'Sleep & Exposure Data Pipeline',
         shape='plaintext',
         fontsize='20',
         fontname='Arial Bold')

# 输入数据（绿色平行四边形）
fig.node('SD', 'Sleep Diary',
         shape='parallelogram',
         fillcolor='#C8E6C9',
         color='#4CAF50')

fig.node('AD', 'Atmopro Data',
         shape='parallelogram',
         fillcolor='#C8E6C9',
         color='#4CAF50')

fig.node('GD', 'Garmin Data',
         shape='parallelogram',
         fillcolor='#C8E6C9',
         color='#4CAF50')

# 处理步骤（蓝色圆角矩形）
fig.node('SO', 'Standardize & Organize',
         shape='box',
         style='rounded,filled',
         fillcolor='#BBDEFB',
         color='#2196F3')

fig.node('ESW', 'Define Extended Sleep Window\n(onset-3h to end)',
         shape='box',
         style='rounded,filled',
         fillcolor='#BBDEFB',
         color='#2196F3')

fig.node('EM', 'Extract Exposure Metrics (Atmopro)',
         shape='box',
         style='rounded,filled',
         fillcolor='#BBDEFB',
         color='#2196F3')

fig.node('SQ', 'Get Sleep Quality Metrics (Garmin)',
         shape='box',
         style='rounded,filled',
         fillcolor='#BBDEFB',
         color='#2196F3')

fig.node('MG', 'Merge into Nightly Dataset',
         shape='box',
         style='rounded,filled',
         fillcolor='#CFD8DC',
         color='#607D8B')

fig.node('DO', 'Data Output & Visualization',
         shape='box',
         style='rounded,filled',
         fillcolor='#CFD8DC',
         color='#607D8B')

# 输出结果（橙色平行四边形）
fig.node('TS', 'Time Series',
         shape='parallelogram',
         fillcolor='#FFE0B2',
         color='#FF9800')

fig.node('ES', 'Exposure Summary',
         shape='parallelogram',
         fillcolor='#FFE0B2',
         color='#FF9800')

fig.node('EAP', 'Exploratory Association Plots',
         shape='parallelogram',
         fillcolor='#FFE0B2',
         color='#FF9800')

# ========================================================================
# 定义连接（边）
# ========================================================================

# 输入 -> Standardize
fig.edge('SD', 'SO')
fig.edge('AD', 'SO')
fig.edge('GD', 'SO')

# Standardize -> Define Window
fig.edge('SO', 'ESW')

# Define Window -> 并行提取
fig.edge('ESW', 'EM')
fig.edge('ESW', 'SQ')

# 提取 -> Merge
fig.edge('EM', 'MG')
fig.edge('SQ', 'MG')

# Merge -> Output
fig.edge('MG', 'DO')

# Output -> 三个结果
fig.edge('DO', 'TS')
fig.edge('DO', 'ES')
fig.edge('DO', 'EAP')

# ========================================================================
# 添加分组（可选，让布局更清晰）
# ========================================================================

# 使用 subgraph 分层
with fig.subgraph(name='cluster_input') as c:
    c.attr(label='', style='invis')
    c.node('SD')
    c.node('AD')
    c.node('GD')

with fig.subgraph(name='cluster_output') as c:
    c.attr(label='', style='invis')
    c.node('TS')
    c.node('ES')
    c.node('EAP')

# ========================================================================
# 渲染并保存
# ========================================================================

print("生成流程图...")

# 保存为 PNG
output_file = 'sleep_exposure_pipeline'
fig.render(output_file, format='png', cleanup=True, view=False)

print(f"✅ 流程图已保存: {output_file}.png")

# 也可以保存为 PDF（矢量图，更清晰）
fig.render(output_file + '_vector', format='pdf', cleanup=True, view=False)
print(f"✅ 矢量版已保存: {output_file}_vector.pdf")

# 显示图形（可选）
# fig.view()

print("\n完成！")