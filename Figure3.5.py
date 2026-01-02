#!/usr/bin/env python3
"""
生成 Figure 5: 三晚暴露与睡眠碎片化的散点图
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# ========================================================================
# 文件路径
# ========================================================================
GARMIN_PATH = "07_35_Kit22_Garmin.csv"
ATMOPRO_PATH = "07_35_Kit22_ATMOPRO.csv"
SLEEPDIARY_PATH = "07_35_Kit22_Sleepdiary.xlsx"
OUTPUT_PNG = "figure5_exposure_sleep_scatter.png"

# ========================================================================
# 辅助函数
# ========================================================================
def find_column_fuzzy(df, candidates, description):
    """模糊匹配列名（忽略大小写、空格、下划线、特殊字符）"""
    def normalize(s):
        return s.lower().replace(' ', '').replace('_', '').replace('.', '').replace(',', '').replace('°', '').replace('ºc', '').replace('c', '')
    
    cols_map = {normalize(c): c for c in df.columns}
    
    for cand in candidates:
        norm_cand = normalize(cand)
        # 完全匹配
        if norm_cand in cols_map:
            print(f"  ✓ {description}: '{cols_map[norm_cand]}'")
            return cols_map[norm_cand]
        # 部分匹配
        for norm_col, orig_col in cols_map.items():
            if norm_cand in norm_col or norm_col in norm_cand:
                print(f"  ✓ {description}: '{orig_col}' (部分匹配)")
                return orig_col
    
    print(f"\n❌ 找不到 {description}")
    print(f"   候选: {candidates}")
    print(f"   实际列名: {list(df.columns)}")
    raise ValueError(f"找不到 {description}")


def parse_duration(val):
    """解析时长（如 '1h 23m' 或 '45m'）"""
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
# 读取睡眠窗口
# ========================================================================
def load_sleep_windows():
    print("\n[1/4] 读取 Sleep Diary")
    diary = pd.read_excel(SLEEPDIARY_PATH)
    print(f"  列名: {list(diary.columns)[:5]}...")
    
    date_col = find_column_fuzzy(diary, ['Date', 'date'], 'Date列')
    start_col = find_column_fuzzy(diary, ['Start time', 'Start', 'start'], 'Start time列')
    end_col = find_column_fuzzy(diary, ['End time', 'End', 'end'], 'End time列')
    activity_col = find_column_fuzzy(diary, ['Activity', 'activity'], 'Activity列')
    
    sleep_df = diary[diary[activity_col].astype(str).str.contains('Sleep', case=False, na=False)].copy()
    sleep_df['date'] = pd.to_datetime(sleep_df[date_col], dayfirst=True).dt.date
    
    def parse_sleep_time(row):
        base = pd.to_datetime(row['date'])
        start = pd.to_datetime(row[start_col], format='%H:%M:%S', errors='coerce').time()
        end = pd.to_datetime(row[end_col], format='%H:%M:%S', errors='coerce').time()
        
        if pd.isna(start) or pd.isna(end):
            return None, None
        
        onset = datetime.combine(base.date(), start)
        end_dt = datetime.combine(base.date(), end)
        if end_dt < onset:
            end_dt += timedelta(days=1)
        return onset, end_dt
    
    windows = {}
    
    # Night1: 2025-10-09
    n1 = sleep_df[sleep_df['date'] == pd.to_datetime('2025-10-09').date()]
    if not n1.empty:
        onset, end = parse_sleep_time(n1.iloc[0])
        if onset:
            windows['Night1'] = {'date': '2025-10-09', 'onset': onset, 'end': end, 'label': '8–9 Oct'}
    
    # Night2: 2025-10-10
    n2 = sleep_df[sleep_df['date'] == pd.to_datetime('2025-10-10').date()]
    if not n2.empty:
        onset, end = parse_sleep_time(n2.iloc[0])
        if onset:
            windows['Night2'] = {'date': '2025-10-10', 'onset': onset, 'end': end, 'label': '9–10 Oct'}
    
    # Night3: 2025-10-14 (固定)
    windows['Night3'] = {
        'date': '2025-10-14',
        'onset': datetime(2025, 10, 13, 23, 0),
        'end': datetime(2025, 10, 14, 8, 0),
        'label': '13–14 Oct'
    }
    
    for night, info in windows.items():
        print(f"  {night}: {info['onset']} -> {info['end']}")
    
    return windows


# ========================================================================
# 计算 ATMOPRO 指标
# ========================================================================
def calculate_atmopro_metrics(sleep_windows):
    print("\n[2/4] 计算 ATMOPRO 指标")
    atmopro = pd.read_csv(ATMOPRO_PATH)
    print(f"  列名: {list(atmopro.columns)}")
    
    # 查找时间列
    time_col = find_column_fuzzy(atmopro, ['Date', 'Time', 'Timestamp', 'DateTime', 'date'], 'Timestamp列')
    
    # 查找 VOC/TVOC 列 - 扩展候选
    voc_col = find_column_fuzzy(atmopro, [
        'TVOC', 'VOC', 'tvoc', 'voc', 'VOC(ppm)', 'TVOC(ppm)', 
        'VOCppm', 'TVOCppm', 'voc ppm', 'tvoc ppm'
    ], 'VOC列')
    
    # 查找 PM2.5 列 - 扩展候选
    pm25_col = find_column_fuzzy(atmopro, [
        'PM2.5', 'PM25', 'PM2_5', 'pm2.5', 'pm25', 
        'PM2.5(ug/m3)', 'PM25(ug/m3)', 'PM2.5 ug/m3',
        'PM2.5ugm3', 'PM25ugm3', 'pm2.5 ug/m3'
    ], 'PM2.5列')
    
    # 解析数据
    atmopro['timestamp'] = pd.to_datetime(atmopro[time_col], dayfirst=True, errors='coerce')
    atmopro = atmopro.dropna(subset=['timestamp'])
    atmopro['VOC'] = pd.to_numeric(atmopro[voc_col], errors='coerce')
    atmopro['PM25'] = pd.to_numeric(atmopro[pm25_col], errors='coerce')
    
    print(f"  有效数据: {len(atmopro)} 行")
    print(f"  时间范围: {atmopro['timestamp'].min()} -> {atmopro['timestamp'].max()}")
    
    results = []
    for night_key in ['Night1', 'Night2', 'Night3']:
        night = sleep_windows[night_key]
        onset = night['onset']
        end = night['end']
        
        # 扩展窗口
        ext_start = onset - timedelta(hours=3)
        ext_mask = (atmopro['timestamp'] >= ext_start) & (atmopro['timestamp'] <= end)
        ext_data = atmopro[ext_mask]
        
        # 睡前3小时
        pre_mask = (atmopro['timestamp'] >= ext_start) & (atmopro['timestamp'] < onset)
        pre_data = atmopro[pre_mask]
        
        voc_mean = ext_data['VOC'].mean()
        pm25_max = pre_data['PM25'].max()
        
        print(f"  {night_key}: VOC={voc_mean:.3f}, PM2.5_max={pm25_max:.1f}")
        
        results.append({
            'Night': night_key,
            'Date': night['date'],
            'Label': night['label'],
            'VOC_mean_extended': voc_mean,
            'PM25_max_presleep3h': pm25_max
        })
    
    return pd.DataFrame(results)


# ========================================================================
# 提取 Garmin Awake time
# ========================================================================
def extract_garmin_awake(sleep_windows):
    print("\n[3/4] 提取 Garmin Awake time")
    garmin = pd.read_csv(GARMIN_PATH)
    print(f"  列名: {list(garmin.columns)[:5]}...")
    
    metric_col = garmin.columns[0]
    date_row = garmin[garmin[metric_col].astype(str).str.lower() == 'date']
    
    if date_row.empty:
        raise ValueError("Garmin 文件中找不到 'Date' 行")
    
    # 解析日期列
    day_cols = garmin.columns[1:]
    dates = {}
    for col in day_cols:
        d = pd.to_datetime(date_row.iloc[0][col], dayfirst=True, errors='coerce').date()
        dates[col] = d
    
    # 查找 Awake time 行
    awake_candidates = ['Awake Time', 'awake time', 'Awake', 'awake']
    awake_row = None
    for cand in awake_candidates:
        rows = garmin[garmin[metric_col].astype(str).str.contains(cand, case=False, na=False)]
        if not rows.empty:
            awake_row = rows.iloc[0]
            print(f"  ✓ 找到 Awake time 行")
            break
    
    if awake_row is None:
        raise ValueError(f"找不到 Awake time 行")
    
    # 提取三晚
    target_dates = {
        'Night1': pd.to_datetime('2025-10-09').date(),
        'Night2': pd.to_datetime('2025-10-10').date(),
        'Night3': pd.to_datetime('2025-10-14').date()
    }
    
    results = []
    for night_key, target_date in target_dates.items():
        found_col = None
        for col, col_date in dates.items():
            if col_date == target_date:
                found_col = col
                break
        
        if not found_col:
            raise ValueError(f"{night_key} ({target_date}) 在 Garmin 中找不到")
        
        awake_val = awake_row[found_col]
        awake_min = parse_duration(awake_val)
        
        print(f"  {night_key} ({target_date}): {awake_min} min")
        
        results.append({
            'Night': night_key,
            'Awake_time_min': awake_min
        })
    
    return pd.DataFrame(results)


# ========================================================================
# 绘制 Figure 5
# ========================================================================
def plot_figure5(summary_df):
    print("\n[4/4] 绘制 Figure 5")
    
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    
    # Panel A
    ax1 = axes[0]
    x1 = summary_df['VOC_mean_extended']
    y1 = summary_df['Awake_time_min']
    labels = summary_df['Label']
    
    ax1.scatter(x1, y1, s=120, alpha=0.7, edgecolors='black', linewidths=1.5, zorder=3)
    
    if len(x1) >= 2 and x1.notna().sum() >= 2:
        z = np.polyfit(x1.dropna(), y1[x1.notna()], 1)
        p = np.poly1d(z)
        x_range = np.linspace(x1.min(), x1.max(), 100)
        ax1.plot(x_range, p(x_range), '--', color='gray', alpha=0.6, linewidth=1.5, zorder=2)
    
    for xi, yi, label in zip(x1, y1, labels):
        ax1.annotate(label, (xi, yi), xytext=(8, 8), textcoords='offset points', fontsize=10)
    
    ax1.set_xlabel('VOC mean during extended sleep window (ppm)', fontsize=11)
    ax1.set_ylabel('Awake time (min)', fontsize=11)
    ax1.set_title('(A) VOC exposure vs sleep fragmentation', fontsize=12, fontweight='bold')
    ax1.grid(True, alpha=0.3, zorder=1)
    
    # Panel B
    ax2 = axes[1]
    x2 = summary_df['PM25_max_presleep3h']
    y2 = summary_df['Awake_time_min']
    
    ax2.scatter(x2, y2, s=120, alpha=0.7, edgecolors='black', linewidths=1.5, zorder=3)
    
    if len(x2) >= 2 and x2.notna().sum() >= 2:
        z = np.polyfit(x2.dropna(), y2[x2.notna()], 1)
        p = np.poly1d(z)
        x_range = np.linspace(x2.min(), x2.max(), 100)
        ax2.plot(x_range, p(x_range), '--', color='gray', alpha=0.6, linewidth=1.5, zorder=2)
    
    for xi, yi, label in zip(x2, y2, labels):
        ax2.annotate(label, (xi, yi), xytext=(8, 8), textcoords='offset points', fontsize=10)
    
    if x2.max() / x2.min() > 50:
        ax2.set_xscale('log')
        print("  ⚠️  Panel B 使用对数刻度")
    
    ax2.set_xlabel('PM2.5 max during pre-sleep 3 h (µg/m³)', fontsize=11)
    ax2.set_ylabel('Awake time (min)', fontsize=11)
    ax2.set_title('(B) Pre-sleep PM2.5 peak vs sleep fragmentation', fontsize=12, fontweight='bold')
    ax2.grid(True, alpha=0.3, zorder=1)
    
    plt.tight_layout()
    plt.savefig(OUTPUT_PNG, dpi=300, bbox_inches='tight')
    print(f"  ✅ 保存: {OUTPUT_PNG}")
    plt.show()


# ========================================================================
# 主函数
# ========================================================================
def main():
    print("=" * 70)
    print("Figure 5: 三晚暴露与睡眠碎片化散点图")
    print("=" * 70)
    
    sleep_windows = load_sleep_windows()
    atmopro_metrics = calculate_atmopro_metrics(sleep_windows)
    garmin_awake = extract_garmin_awake(sleep_windows)
    
    summary = atmopro_metrics.merge(garmin_awake, on='Night')
    
    print("\n" + "=" * 70)
    print("汇总表:")
    print("=" * 70)
    print(summary[['Night', 'Label', 'VOC_mean_extended', 'PM25_max_presleep3h', 'Awake_time_min']])
    print("=" * 70)
    
    plot_figure5(summary)
    print("\n✅ 完成！")


if __name__ == "__main__":
    main()