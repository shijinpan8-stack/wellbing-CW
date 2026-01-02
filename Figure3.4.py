#!/usr/bin/env python3
"""
生成 Figure 3: Night-level exposure summary
- Panel A: VOC during extended sleep window (mean & p95)
- Panel B: Pre-sleep PM2.5 exposure (max & exceedance minutes)
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# ========================================================================
# 配置
# ========================================================================
ATMOPRO_PATH = "07_35_Kit22_ATMOPRO.csv"
OUTPUT_PNG = "figure3_exposure_summary.png"

# PM2.5 超阈值标准（µg/m³）
PM25_THRESHOLD = 15.0

# 三晚睡眠窗口（显式定义）
SLEEP_WINDOWS = {
    'Night1': {
        'label': '8–9 Oct',
        'onset': datetime(2025, 10, 9, 1, 24),
        'end': datetime(2025, 10, 9, 7, 59)
    },
    'Night2': {
        'label': '9–10 Oct',
        'onset': datetime(2025, 10, 9, 23, 0),
        'end': datetime(2025, 10, 10, 6, 26)
    },
    'Night3': {
        'label': '13–14 Oct',
        'onset': datetime(2025, 10, 13, 23, 0),
        'end': datetime(2025, 10, 14, 6, 39)
    }
}

# ========================================================================
# 辅助函数：列名自适配
# ========================================================================
def find_column_fuzzy(df, candidates, description):
    """模糊匹配列名（忽略大小写、空格、特殊字符）"""
    def normalize(s):
        return s.lower().replace(' ', '').replace('_', '').replace('.', '').replace(',', '').replace('(', '').replace(')', '').replace('°', '').replace('/', '')
    
    cols_map = {normalize(c): c for c in df.columns}
    
    for cand in candidates:
        norm_cand = normalize(cand)
        # 完全匹配
        if norm_cand in cols_map:
            print(f"  ✓ 找到 {description}: '{cols_map[norm_cand]}'")
            return cols_map[norm_cand]
        # 部分匹配
        for norm_col, orig_col in cols_map.items():
            if norm_cand in norm_col or norm_col in norm_cand:
                print(f"  ✓ 找到 {description}: '{orig_col}' (模糊匹配)")
                return orig_col
    
    print(f"\n❌ 找不到 {description}")
    print(f"   候选列名: {candidates}")
    print(f"   文件实际列名: {list(df.columns)}")
    raise ValueError(f"找不到 {description}")


# ========================================================================
# 从 ATMOPRO 计算暴露指标
# ========================================================================
def calculate_exposure_metrics():
    """
    计算三晚的暴露指标：
    - VOC_mean_extended: 扩展窗口 VOC 均值
    - VOC_p95_extended: 扩展窗口 VOC 第95百分位
    - PM25_max_presleep3h: 睡前3小时 PM2.5 最大值
    - PM25_exceed_minutes_presleep3h: 睡前3小时 PM2.5 超阈值分钟数
    """
    print("\n" + "=" * 70)
    print("读取 ATMOPRO 数据")
    print("=" * 70)
    
    atmopro = pd.read_csv(ATMOPRO_PATH)
    print(f"文件列名: {list(atmopro.columns)}")
    
    # 查找列名
    time_col = find_column_fuzzy(atmopro, 
        ['Date', 'Time', 'Timestamp', 'DateTime', 'date', 'time'], 
        'Timestamp列')
    
    voc_col = find_column_fuzzy(atmopro,
        ['TVOC', 'VOC', 'tvoc', 'voc', 'VOCppm', 'TVOCppm', 'VOC(ppm)', 'TVOC(ppm)', 'voc ppm'],
        'VOC列')
    
    pm25_col = find_column_fuzzy(atmopro,
        ['PM2.5', 'PM25', 'PM2_5', 'pm2.5', 'pm25', 'PM2.5ugm3', 'PM25ugm3', 'PM2.5(ug/m3)', 'PM2.5 ug/m3'],
        'PM2.5列')
    
    # 解析数据
    atmopro['timestamp'] = pd.to_datetime(atmopro[time_col], dayfirst=True, errors='coerce')
    atmopro = atmopro.dropna(subset=['timestamp'])
    atmopro['VOC'] = pd.to_numeric(atmopro[voc_col], errors='coerce')
    atmopro['PM25'] = pd.to_numeric(atmopro[pm25_col], errors='coerce')
    
    print(f"\n数据摘要:")
    print(f"  有效行数: {len(atmopro)}")
    print(f"  时间范围: {atmopro['timestamp'].min()} -> {atmopro['timestamp'].max()}")
    print(f"  VOC 范围: {atmopro['VOC'].min():.3f} - {atmopro['VOC'].max():.3f} ppm")
    print(f"  PM2.5 范围: {atmopro['PM25'].min():.1f} - {atmopro['PM25'].max():.1f} µg/m³")
    
    # 计算每晚指标
    print("\n" + "=" * 70)
    print("计算每晚暴露指标")
    print("=" * 70)
    
    results = []
    
    for night_key in ['Night1', 'Night2', 'Night3']:
        night = SLEEP_WINDOWS[night_key]
        onset = night['onset']
        end = night['end']
        label = night['label']
        
        print(f"\n{label} ({night_key}):")
        print(f"  睡眠时间: {onset} -> {end}")
        
        # 扩展睡眠窗口: [onset-3h, end]
        extended_start = onset - timedelta(hours=3)
        extended_end = end
        extended_mask = (atmopro['timestamp'] >= extended_start) & (atmopro['timestamp'] <= extended_end)
        extended_data = atmopro[extended_mask]
        
        # 睡前3小时: [onset-3h, onset)
        presleep_start = onset - timedelta(hours=3)
        presleep_end = onset
        presleep_mask = (atmopro['timestamp'] >= presleep_start) & (atmopro['timestamp'] < presleep_end)
        presleep_data = atmopro[presleep_mask]
        
        # VOC 指标（扩展窗口）
        voc_mean = extended_data['VOC'].mean()
        voc_p95 = extended_data['VOC'].quantile(0.95)
        
        # PM2.5 指标（睡前3小时）
        pm25_max = presleep_data['PM25'].max()
        pm25_exceed_count = (presleep_data['PM25'] > PM25_THRESHOLD).sum()
        
        print(f"  扩展窗口数据点: {len(extended_data)}")
        print(f"  VOC 均值: {voc_mean:.3f} ppm")
        print(f"  VOC p95: {voc_p95:.3f} ppm")
        print(f"  睡前3h数据点: {len(presleep_data)}")
        print(f"  PM2.5 最大值: {pm25_max:.1f} µg/m³")
        print(f"  PM2.5 超阈值分钟数 (>{PM25_THRESHOLD} µg/m³): {pm25_exceed_count} min")
        
        results.append({
            'Night': night_key,
            'Label': label,
            'VOC_mean_extended': voc_mean,
            'VOC_p95_extended': voc_p95,
            'PM25_max_presleep3h': pm25_max,
            'PM25_exceed_minutes_presleep3h': pm25_exceed_count
        })
    
    return pd.DataFrame(results)


# ========================================================================
# 绘制 Figure 3
# ========================================================================
def plot_figure3(summary_df):
    """
    绘制 1x2 子图:
    Panel A: VOC summary (mean & p95)
    Panel B: PM2.5 pre-sleep summary (max & exceedance minutes, dual y-axis)
    """
    print("\n" + "=" * 70)
    print("绘制 Figure 3")
    print("=" * 70)
    
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    labels = summary_df['Label']
    x_pos = np.arange(len(labels))
    
    # ========== Panel A: VOC summary ==========
    ax1 = axes[0]
    
    voc_mean = summary_df['VOC_mean_extended']
    voc_p95 = summary_df['VOC_p95_extended']
    
    # 绘制点图（实心=均值，空心=p95）
    ax1.plot(x_pos, voc_mean, 'o-', markersize=10, linewidth=2, 
             label='Mean', color='steelblue', markeredgewidth=1.5)
    ax1.plot(x_pos, voc_p95, 'o--', markersize=10, linewidth=2, 
             label='95th percentile', color='coral', markerfacecolor='white', 
             markeredgewidth=2, markeredgecolor='coral')
    
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(labels, fontsize=11)
    ax1.set_ylabel('VOC (ppm)', fontsize=12, fontweight='bold')
    ax1.set_title('(A) VOC during extended sleep window', fontsize=13, fontweight='bold', pad=15)
    ax1.legend(loc='upper left', fontsize=10, framealpha=0.9)
    ax1.grid(True, alpha=0.3, linestyle='--')
    ax1.set_ylim(bottom=0)
    
    # 标注数值
    for i, (m, p) in enumerate(zip(voc_mean, voc_p95)):
        ax1.text(i, m, f'{m:.2f}', ha='center', va='bottom', fontsize=9, color='steelblue')
        ax1.text(i, p, f'{p:.2f}', ha='center', va='bottom', fontsize=9, color='coral')
    
    # ========== Panel B: PM2.5 pre-sleep summary (dual y-axis) ==========
    ax2 = axes[1]
    
    pm25_max = summary_df['PM25_max_presleep3h']
    pm25_exceed = summary_df['PM25_exceed_minutes_presleep3h']
    
    # 左轴：PM2.5 最大值（柱状图）
    bar_width = 0.35
    bars1 = ax2.bar(x_pos - bar_width/2, pm25_max, bar_width, 
                     label=f'PM2.5 max', color='indianred', alpha=0.7, edgecolor='black')
    
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(labels, fontsize=11)
    ax2.set_ylabel('PM2.5 max (µg/m³)', fontsize=12, fontweight='bold', color='indianred')
    ax2.tick_params(axis='y', labelcolor='indianred')
    ax2.set_ylim(bottom=0)
    
    # 标注数值
    for i, val in enumerate(pm25_max):
        ax2.text(i - bar_width/2, val, f'{val:.1f}', ha='center', va='bottom', 
                fontsize=9, color='indianred', fontweight='bold')
    
    # 右轴：超阈值分钟数（折线图）
    ax2_right = ax2.twinx()
    line2 = ax2_right.plot(x_pos + bar_width/2, pm25_exceed, 'o-', markersize=10, linewidth=2,
                            label=f'Exceedance (>{PM25_THRESHOLD} µg/m³)', 
                            color='darkgreen', markeredgewidth=1.5)
    
    ax2_right.set_ylabel(f'Exceedance minutes (>{PM25_THRESHOLD} µg/m³)', 
                         fontsize=12, fontweight='bold', color='darkgreen')
    ax2_right.tick_params(axis='y', labelcolor='darkgreen')
    ax2_right.set_ylim(bottom=0)
    
    # 标注数值
    for i, val in enumerate(pm25_exceed):
        ax2_right.text(i + bar_width/2, val, f'{int(val)}', ha='center', va='bottom',
                      fontsize=9, color='darkgreen', fontweight='bold')
    
    ax2.set_title('(B) Pre-sleep PM2.5 exposure', fontsize=13, fontweight='bold', pad=15)
    ax2.grid(True, alpha=0.3, linestyle='--', axis='y')
    
    # 合并图例
    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_right.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=10, framealpha=0.9)
    
    plt.tight_layout()
    plt.savefig(OUTPUT_PNG, dpi=300, bbox_inches='tight', facecolor='white')
    print(f"\n✅ 图表已保存: {OUTPUT_PNG}")
    plt.show()


# ========================================================================
# 主函数
# ========================================================================
def main():
    print("\n" + "=" * 70)
    print("Figure 3: Night-level Exposure Summary")
    print("=" * 70)
    print(f"PM2.5 超阈值标准: >{PM25_THRESHOLD} µg/m³")
    
    # 计算指标
    summary_df = calculate_exposure_metrics()
    
    # 打印汇总表
    print("\n" + "=" * 70)
    print("三晚暴露汇总表")
    print("=" * 70)
    display_df = summary_df[['Label', 'VOC_mean_extended', 'VOC_p95_extended', 
                              'PM25_max_presleep3h', 'PM25_exceed_minutes_presleep3h']].copy()
    display_df.columns = ['Night', 'VOC Mean (ppm)', 'VOC p95 (ppm)', 
                          'PM2.5 Max (µg/m³)', f'PM2.5 Exceed min (>{PM25_THRESHOLD})']
    print(display_df.to_string(index=False))
    print("=" * 70)
    
    # 绘图
    plot_figure3(summary_df)
    
    print("\n✅ 全部完成！")
    print(f"   输出文件: {OUTPUT_PNG}")


if __name__ == "__main__":
    main()