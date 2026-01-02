#!/usr/bin/env python3
"""
生成睡眠组成堆叠柱状图
- 横轴：三晚日期
- 纵轴：时长（分钟）
- 不同睡眠阶段用不同颜色堆叠
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import warnings
warnings.filterwarnings('ignore')

# ========================================================================
# 配置
# ========================================================================
GARMIN_PATH = "07_35_Kit22_Garmin.csv"
OUTPUT_PNG = "sleep_composition_bar.png"

# 三晚标签
NIGHT_LABELS = ['8–9 Oct', '9–10 Oct', '13–14 Oct']
TARGET_DATES = ['2025-10-09', '2025-10-10', '2025-10-14']

# 睡眠阶段颜色（学术配色 - 从深到浅）
COLORS = {
    'Deep Sleep': '#1e3a5f',
    'REM Sleep': '#3a7ca5',
    'Light Sleep': '#81b7d2',
    'Awake': '#e63946'
}

# ========================================================================
# 辅助函数
# ========================================================================
def parse_duration(val):
    """解析时长（'1h 23m' 或 '45m'）为分钟数"""
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    if s in ['--', '—', '', 'nan']:
        return np.nan
    
    import re
    h = m = 0
    h_match = re.search(r'(\d+)\s*h', s, re.I)
    m_match = re.search(r'(\d+)\s*m', s, re.I)
    if h_match:
        h = int(h_match.group(1))
    if m_match:
        m = int(m_match.group(1))
    return h * 60 + m


# ========================================================================
# 读取 Garmin 睡眠数据
# ========================================================================
def load_sleep_composition():
    print("\n" + "=" * 70)
    print("读取 Garmin 睡眠组成数据")
    print("=" * 70)
    
    garmin = pd.read_csv(GARMIN_PATH)
    
    metric_col = garmin.columns[0]
    date_row = garmin[garmin[metric_col].astype(str).str.lower() == 'date']
    
    if date_row.empty:
        raise ValueError("Garmin 文件中找不到 'Date' 行")
    
    # 解析日期列
    day_cols = garmin.columns[1:]
    dates = {}
    for col in day_cols:
        date_val = date_row.iloc[0][col]
        d = pd.to_datetime(date_val, dayfirst=True, errors='coerce')
        if pd.notna(d):
            dates[col] = d.date()
    
    print(f"找到 {len(dates)} 天的数据")
    
    # 查找睡眠阶段行
    def find_metric_row(metric_names):
        for name in metric_names:
            rows = garmin[garmin[metric_col].astype(str).str.contains(name, case=False, na=False)]
            if not rows.empty:
                print(f"  ✓ 找到指标: {name}")
                return rows.iloc[0]
        return None
    
    deep_row = find_metric_row(['Deep Sleep Duration', 'Deep Sleep', 'deep'])
    light_row = find_metric_row(['Light Sleep Duration', 'Light Sleep', 'light'])
    rem_row = find_metric_row(['REM Duration', 'REM Sleep', 'REM'])
    awake_row = find_metric_row(['Awake Time', 'Awake Duration', 'awake'])
    total_row = find_metric_row(['Total Sleep Duration', 'Total Sleep', 'total'])
    
    if awake_row is None:
        raise ValueError("找不到 Awake Time 行")
    if total_row is None:
        raise ValueError("找不到 Total Sleep Duration 行")
    
    # 提取三晚数据
    results = []
    
    for i, target_date_str in enumerate(TARGET_DATES):
        target_date = pd.to_datetime(target_date_str).date()
        label = NIGHT_LABELS[i]
        
        found_col = None
        for col, col_date in dates.items():
            if col_date == target_date:
                found_col = col
                break
        
        if not found_col:
            print(f"  ⚠️  {label} ({target_date}) 在 Garmin 中找不到")
            results.append({
                'Night': label,
                'Deep Sleep': np.nan,
                'Light Sleep': np.nan,
                'REM Sleep': np.nan,
                'Awake': np.nan,
                'Total': np.nan
            })
            continue
        
        deep_min = parse_duration(deep_row[found_col]) if deep_row is not None else np.nan
        light_min = parse_duration(light_row[found_col]) if light_row is not None else np.nan
        rem_min = parse_duration(rem_row[found_col]) if rem_row is not None else np.nan
        awake_min = parse_duration(awake_row[found_col]) if awake_row is not None else np.nan
        total_min = parse_duration(total_row[found_col]) if total_row is not None else np.nan
        
        print(f"\n  {label}:")
        print(f"    Deep: {deep_min if pd.notna(deep_min) else 'Missing'} min")
        print(f"    Light: {light_min if pd.notna(light_min) else 'Missing'} min")
        print(f"    REM: {rem_min if pd.notna(rem_min) else 'Missing'} min")
        print(f"    Awake: {awake_min if pd.notna(awake_min) else 'Missing'} min")
        print(f"    Total: {total_min if pd.notna(total_min) else 'Missing'} min")
        
        results.append({
            'Night': label,
            'Deep Sleep': deep_min,
            'Light Sleep': light_min,
            'REM Sleep': rem_min,
            'Awake': awake_min,
            'Total': total_min
        })
    
    return pd.DataFrame(results)


# ========================================================================
# 绘制堆叠柱状图
# ========================================================================
def plot_sleep_composition(sleep_df):
    print("\n" + "=" * 70)
    print("绘制睡眠组成图")
    print("=" * 70)
    
    fig, ax = plt.subplots(figsize=(14, 7))
    
    fig.patch.set_facecolor('white')
    ax.set_facecolor('#f8f9fa')
    
    nights = sleep_df['Night']
    x_pos = np.arange(len(nights))
    
    # 验证数据关系
    print("\n验证数据关系:")
    for i in range(len(sleep_df)):
        total = sleep_df.loc[i, 'Total']
        deep = sleep_df.loc[i, 'Deep Sleep'] if pd.notna(sleep_df.loc[i, 'Deep Sleep']) else 0
        light = sleep_df.loc[i, 'Light Sleep'] if pd.notna(sleep_df.loc[i, 'Light Sleep']) else 0
        rem = sleep_df.loc[i, 'REM Sleep'] if pd.notna(sleep_df.loc[i, 'REM Sleep']) else 0
        awake = sleep_df.loc[i, 'Awake'] if pd.notna(sleep_df.loc[i, 'Awake']) else 0
        
        print(f"  {sleep_df.loc[i, 'Night']}: Total={total}, Deep+Light+REM={deep+light+rem}, Awake={awake}")
    
    stages = ['Deep Sleep', 'REM Sleep', 'Light Sleep']
    
    bottom = np.zeros(len(nights))
    bar_width = 0.45
    
    for stage in stages:
        values = sleep_df[stage].fillna(0)
        
        ax.bar(x_pos, values, bar_width, bottom=bottom, 
               label=stage, color=COLORS[stage], 
               edgecolor='white', linewidth=2.5, alpha=0.95)
        
        for i, (val, orig_val) in enumerate(zip(values, sleep_df[stage])):
            if pd.notna(orig_val) and orig_val > 20:  # 只标注大于20分钟的
                y_pos = bottom[i] + val / 2
                total = sleep_df.loc[i, 'Total']
                pct = (orig_val / total) * 100
                ax.text(i, y_pos, f'{int(orig_val)} min\n{pct:.1f}%', 
                       ha='center', va='center', fontsize=10, 
                       fontweight='bold', color='white',
                       bbox=dict(boxstyle='round,pad=0.3', 
                                facecolor='black', alpha=0.25, edgecolor='none'))
            elif pd.isna(orig_val) and stage == 'Deep Sleep':
                # Missing 标注在 Deep Sleep 应该占据的位置
                # 找到其他阶段的总高度，放在中间位置
                other_height = (sleep_df.loc[i, 'REM Sleep'] if pd.notna(sleep_df.loc[i, 'REM Sleep']) else 0) + \
                               (sleep_df.loc[i, 'Light Sleep'] if pd.notna(sleep_df.loc[i, 'Light Sleep']) else 0)
                y_pos = other_height / 3  # 放在底部1/3的位置
                ax.text(i, y_pos, 'Missing', 
                       ha='center', va='center', fontsize=10, 
                       fontweight='bold', color='#8b0000',
                       bbox=dict(boxstyle='round,pad=0.5', 
                                facecolor='#ffe6e6', edgecolor='#8b0000', 
                                linewidth=2, alpha=0.9))
        
        bottom += values
    
    ax.set_xticks(x_pos)
    ax.set_xticklabels(nights, fontsize=13, fontweight='bold')
    ax.set_ylabel('Duration (minutes)', fontsize=14, fontweight='bold', labelpad=10)
    ax.set_xlabel('Night', fontsize=14, fontweight='bold', labelpad=10)
    
    handles, labels_list = ax.get_legend_handles_labels()
    ax.legend(reversed(handles), reversed(labels_list), 
             loc='upper center', fontsize=11, framealpha=0.95, 
             edgecolor='gray', fancybox=True, shadow=True,
             title='Sleep Stages', title_fontsize=12,
             bbox_to_anchor=(0.5, 0.98), ncol=3)  # 向下调整
    
    ax.grid(True, axis='y', alpha=0.25, linestyle='--', linewidth=1)
    ax.set_axisbelow(True)
    
    max_height = sleep_df['Total'].max() * 1.2
    ax.set_ylim(bottom=0, top=max_height)
    
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_linewidth(1.5)
    ax.spines['bottom'].set_linewidth(1.5)
    
    for i in range(len(nights)):
        total = sleep_df.loc[i, 'Total']
        y_pos = total + 15
        ax.text(i, y_pos, f'Total: {int(total)} min', 
               ha='center', va='bottom', fontsize=10, 
               fontweight='bold', color='#2c3e50',
               bbox=dict(boxstyle='round,pad=0.3', 
                        facecolor='white', edgecolor='gray', alpha=0.8))
    
    plt.tight_layout()
    plt.savefig(OUTPUT_PNG, dpi=300, bbox_inches='tight', facecolor='white')
    print(f"\n✅ 图表已保存: {OUTPUT_PNG}")
    plt.show()


# ========================================================================
# 主函数
# ========================================================================
def main():
    print("\n" + "=" * 70)
    print("睡眠组成堆叠柱状图生成器")
    print("=" * 70)
    
    sleep_df = load_sleep_composition()
    
    print("\n" + "=" * 70)
    print("睡眠组成汇总表")
    print("=" * 70)
    print(sleep_df.to_string(index=False))
    print("=" * 70)
    
    plot_sleep_composition(sleep_df)
    
    print("\n✅ 完成！")
    print(f"   输出文件: {OUTPUT_PNG}")


if __name__ == "__main__":
    main()