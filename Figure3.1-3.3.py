import os
import re
import glob
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# ========================================================================
# 🔧 配置区域 - 在这里修改时间范围和其他设置
# ========================================================================

# ✅ 时间范围选择（本地时间）
# 方式1: 选择整天（从当天00:00到23:59）
USE_FULL_DAYS = False
START_DATE = "2025-10-09"  # 👈 改这里：开始日期
END_DATE = "2025-10-09"    # 👈 改这里：结束日期

# 方式2: 精确时间范围（如果 USE_FULL_DAYS = False）
START_DATETIME = "2025-10-13 20:00:00"  # 👈 改这里：开始时间
END_DATETIME = "2025-10-14 06:39:00"    # 👈 改这里：结束时间

# ✅ 睡眠阴影设置（可选）
SHOW_SLEEP_SHADE = True  # 👈 改这里：是否显示睡眠阴影 (True/False)

# 手动输入睡眠时间段（可以添加多个）
SLEEP_PERIODS = [
    {"start": "2025-10-13 23:00:00", "end": "2025-10-14 06:39:00"},  # 👈 改这里：睡眠开始和结束时间
    # {"start": "2025-10-09 22:30:00", "end": "2025-10-10 06:30:00"},  # 可以添加更多睡眠段
]

# ✅ 其他设置
LOCAL_UTC_OFFSET_HOURS = 1  # UK 夏令时常用 +1
OUTDIR = "outputs"
os.makedirs(OUTDIR, exist_ok=True)

# 断线阈值：两点之间间隔超过多少分钟就断开折线
PLOT_GAP_MINUTES = 30

# ========================================================================
# 以下是程序代码，通常不需要修改
# ========================================================================

def find_file(patterns, required=True):
    """在多个通配符里找文件;若命中多个,优先选最近修改的那个。"""
    all_hits = []
    for p in patterns:
        hits = glob.glob(p)
        all_hits.extend(hits)

    all_hits = sorted(set(all_hits))
    if not all_hits:
        if required:
            raise FileNotFoundError(
                f"找不到文件:尝试过 {patterns}\n当前目录文件:{sorted(glob.glob('*'))}"
            )
        return None

    if len(all_hits) == 1:
        return all_hits[0]

    all_hits = sorted(all_hits, key=lambda x: os.path.getmtime(x), reverse=True)
    print(f"[find_file] 匹配到多个文件,已自动选择最新修改的:{all_hits[0]}")
    print("           其它候选:", all_hits[1:])
    return all_hits[0]


def normalize_columns(cols):
    """修复常见乱码/隐藏字符,让列名更稳定可匹配。"""
    out = []
    for c in cols:
        s = str(c)
        s = s.replace("\ufeff", "")
        s = s.replace("\u00A0", " ")
        s = s.strip()
        s = s.replace("Ëš", "°")
        s = s.replace("Â³", "3")
        s = s.replace("³", "3")
        s = s.replace("μ", "u").replace("µ", "u")
        s = re.sub(r"\s+", " ", s)
        out.append(s)
    return out


def find_col(df, must_contain_all):
    """在 df.columns 里找一个列名,要求包含所有关键词(不区分大小写)。"""
    must = [m.lower() for m in must_contain_all]
    for c in df.columns:
        lc = c.lower().replace(',', '').replace(' ', '')  # 移除逗号和空格
        if all(m.replace(',', '').replace(' ', '') in lc for m in must):
            return c
    return None


def parse_duration_to_minutes(x):
    """把 Garmin 里的 '7h 30m' '55m' '--' 转成分钟数(float or NaN)"""
    if pd.isna(x):
        return np.nan
    s = str(x).strip()
    if s in ["--", "—", "nan", "NaN", ""]:
        return np.nan
    h = 0
    m = 0
    mh = re.search(r"(\d+)\s*h", s)
    mm = re.search(r"(\d+)\s*m", s)
    if mh:
        h = int(mh.group(1))
    if mm:
        m = int(mm.group(1))
    return float(h * 60 + m) if (mh or mm) else np.nan


def quick_check(name, df, ts_col="timestamp"):
    if df is None or df.empty:
        print(f"[{name}] EMPTY")
        return
    print(f"[{name}] rows={len(df)} range=({df[ts_col].min()} -> {df[ts_col].max()})")
    try:
        u = sorted(pd.to_datetime(df[ts_col]).dt.date.unique())
        print(f"[{name}] unique dates:", u if len(u) <= 10 else f"{u[:5]} ... {u[-5:]}")
    except Exception:
        pass


def break_line_on_gaps(df, ts_col, value_cols, gap_minutes=30):
    """在时间间隔超过 gap_minutes 的地方插入一行 NaN,用于让折线断开。"""
    d = df.sort_values(ts_col).reset_index(drop=True).copy()
    if d.empty:
        return d

    thr = pd.Timedelta(minutes=gap_minutes)
    pieces = [d.iloc[[0]]]

    for i in range(1, len(d)):
        dt = d.loc[i, ts_col] - d.loc[i - 1, ts_col]
        if pd.notna(dt) and dt > thr:
            nan_row = {ts_col: d.loc[i - 1, ts_col] + pd.Timedelta(seconds=1)}
            for c in value_cols:
                nan_row[c] = np.nan
            pieces.append(pd.DataFrame([nan_row]))
        pieces.append(d.iloc[[i]])

    return pd.concat(pieces, ignore_index=True)


# ========= 读取数据函数 =========
def load_atmopro(path):
    df = pd.read_csv(path)
    df.columns = normalize_columns(df.columns)
    
    print("ATMOPRO 列名:", list(df.columns))  # 调试：打印列名

    time_col = find_col(df, ["date"])
    voc_col = find_col(df, ["voc"])
    pm25_col = find_col(df, ["pm25"]) or find_col(df, ["pm2.5"])  # PM2.5, ug/m³
    temp_col = find_col(df, ["temperature"])
    rh_col = find_col(df, ["humidity"])

    missing = [("Date", time_col), ("VOC", voc_col), ("PM2.5", pm25_col),
               ("Temperature", temp_col), ("Humidity", rh_col)]
    missing = [name for name, col in missing if col is None]
    if missing:
        raise ValueError(f"ATMOPRO 缺少关键列:{missing}\n当前列名:{list(df.columns)}")

    ts = pd.to_datetime(df[time_col], errors="coerce", dayfirst=True)
    df["timestamp"] = ts
    df = df.dropna(subset=["timestamp"]).sort_values("timestamp")

    out = df[["timestamp", voc_col, pm25_col, temp_col, rh_col]].copy()
    out.columns = ["timestamp", "VOC_ppm", "PM25_ugm3", "Temp_C", "RH_pct"]

    for c in ["VOC_ppm", "PM25_ugm3", "Temp_C", "RH_pct"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")

    print(f"ATMOPRO 加载完成: {len(out)} 行")
    print(f"  VOC 非空: {out['VOC_ppm'].notna().sum()} 行")
    print(f"  PM2.5 非空: {out['PM25_ugm3'].notna().sum()} 行")
    
    return out


def load_lys(path):
    df = pd.read_csv(path)
    df.columns = normalize_columns(df.columns)

    tcol = find_col(df, ["timestamp", "utc"]) or find_col(df, ["timestamp"])
    lux_col = find_col(df, ["lux"])
    medi_col = find_col(df, ["medi"])

    if tcol is None or lux_col is None or medi_col is None:
        raise ValueError(f"LYS 缺少关键列。当前列名:{list(df.columns)}")

    ts = pd.to_datetime(df[tcol], errors="coerce", format="%d-%m-%Y %H.%M.%S")
    if ts.isna().mean() > 0.1:
        ts = pd.to_datetime(df[tcol], errors="coerce", dayfirst=True)

    df["timestamp_utc"] = ts
    df = df.dropna(subset=["timestamp_utc"]).sort_values("timestamp_utc")

    df["timestamp_local"] = df["timestamp_utc"] + pd.Timedelta(hours=LOCAL_UTC_OFFSET_HOURS)

    out = df[["timestamp_local", lux_col, medi_col]].copy()
    out.columns = ["timestamp", "lux", "mEDI"]
    out["lux"] = pd.to_numeric(out["lux"], errors="coerce")
    out["mEDI"] = pd.to_numeric(out["mEDI"], errors="coerce")
    out = out.dropna(subset=["lux", "mEDI"])
    return out


def load_garmin_table(path):
    raw = pd.read_csv(path)
    metric_col = raw.columns[0]
    days = [c for c in raw.columns[1:]]

    date_row = raw.loc[raw[metric_col].astype(str).str.strip().str.lower() == "date"]
    if date_row.empty:
        raise ValueError("Garmin 表里找不到 'Date' 行,无法识别每列日期。")

    day_dates = {}
    for dcol in days:
        day_dates[dcol] = pd.to_datetime(date_row.iloc[0][dcol], dayfirst=True, errors="coerce").date()

    def get_value(metric_name):
        row = raw.loc[raw[metric_col].astype(str).str.strip().str.lower() == metric_name.lower()]
        if row.empty:
            return {d: np.nan for d in days}
        return {d: row.iloc[0][d] for d in days}

    metrics = {
        "Total Sleep Duration": "tst_min",
        "Deep Sleep Duration": "deep_min",
        "Light Sleep Duration": "light_min",
        "REM Duration": "rem_min",
        "Awake Time": "awake_min",
        "Resting Heart Rate": "rhr_bpm",
    }

    rows = []
    for dcol in days:
        row = {"date": day_dates[dcol]}
        for src_metric, dst in metrics.items():
            val = get_value(src_metric)[dcol]
            if dst.endswith("_min"):
                row[dst] = parse_duration_to_minutes(val)
            else:
                try:
                    row[dst] = float(str(val).strip())
                except Exception:
                    row[dst] = val
        rows.append(row)

    out = pd.DataFrame(rows).sort_values("date")
    return out


# ========= 按时间范围过滤 =========
def filter_by_time_range(df, start, end, ts_col="timestamp"):
    """过滤指定时间范围的数据"""
    if df.empty:
        return df
    
    d = df.copy()
    mask = (d[ts_col] >= start) & (d[ts_col] <= end)
    filtered = d.loc[mask].copy()
    
    print(f"  时间范围: {start} 到 {end}")
    print(f"  过滤前: {len(d)} 行")
    print(f"  过滤后: {len(filtered)} 行")
    
    return filtered


# ========= 画图函数（分开三张图）=========
def plot_voc_pm25(aq, start_time, end_time, date_label, sleep_periods=None):
    """绘制VOC和PM2.5（单独一张图）"""
    if aq.empty:
        print("警告: ATMOPRO数据为空，跳过绘图")
        return
    
    # 直接使用原始数据，不做断线处理
    aq_plot = aq.copy()

    fig, ax1 = plt.subplots(figsize=(14, 5))

    voc_color = "tab:blue"
    pm25_color = "tab:orange"
    shade_color = "lightgrey"

    # VOC
    ax1.plot(aq_plot["timestamp"], aq_plot["VOC_ppm"],
             label="VOC (ppm)", color=voc_color, linewidth=1.8)
    ax1.set_ylabel("VOC (ppm)", color=voc_color, fontsize=13, fontweight='bold')
    ax1.tick_params(axis="y", labelcolor=voc_color)
    ax1.set_xlabel("Local time", fontsize=12, fontweight='bold')

    # PM2.5
    ax1b = ax1.twinx()
    pm = aq_plot["PM25_ugm3"].copy().clip(lower=0.1)
    ax1b.plot(aq_plot["timestamp"], pm,
              label="PM2.5 (µg/m³)", color=pm25_color, linewidth=1.8)
    ax1b.set_yscale("log")
    ax1b.set_ylabel("PM2.5 (µg/m³)", color=pm25_color, fontsize=13, fontweight='bold')
    ax1b.tick_params(axis="y", labelcolor=pm25_color)

    # 睡眠阴影
    if sleep_periods:
        for period in sleep_periods:
            sleep_start = pd.to_datetime(period["start"])
            sleep_end = pd.to_datetime(period["end"])
            if sleep_end >= start_time and sleep_start <= end_time:
                ax1.axvspan(max(sleep_start, start_time), min(sleep_end, end_time),
                           color=shade_color, alpha=0.3, linewidth=0,
                           label="Sleep" if period == sleep_periods[0] else "")

    ax1.set_title(f"Air Quality - {date_label}", fontsize=14, fontweight='bold', pad=15)

    # X轴时间格式
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d %H:%M'))
    ax1.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=10)

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1b.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=11)

    ax1.set_xlim(start_time, end_time)
    ax1.grid(True, alpha=0.3)

    plt.tight_layout()
    filename = f"AirQuality_{date_label.replace(' ', '_').replace('/', '-').replace(':', '-')}.png"
    out = os.path.join(OUTDIR, filename)
    plt.savefig(out, dpi=300, bbox_inches='tight')
    plt.show()
    print(f"已保存: {out}")


def plot_thermal(aq, start_time, end_time, date_label, sleep_periods=None):
    """绘制温度和湿度（单独一张图）"""
    if aq.empty:
        print("警告: ATMOPRO数据为空，跳过绘图")
        return
    
    # 直接使用原始数据，不做断线处理
    aq_plot = aq.copy()

    fig, ax2 = plt.subplots(figsize=(14, 5))

    temp_color = "tab:red"
    rh_color = "tab:green"
    shade_color = "lightgrey"

    # Temperature
    ax2.plot(aq_plot["timestamp"], aq_plot["Temp_C"],
             label="Temperature (°C)", color=temp_color, linewidth=1.8)
    ax2.set_ylabel("Temperature (°C)", color=temp_color, fontsize=13, fontweight='bold')
    ax2.tick_params(axis="y", labelcolor=temp_color)
    ax2.set_xlabel("Local time", fontsize=12, fontweight='bold')

    # Humidity
    ax2b = ax2.twinx()
    ax2b.plot(aq_plot["timestamp"], aq_plot["RH_pct"],
              label="Relative Humidity (%)", color=rh_color, linewidth=1.8)
    ax2b.set_ylabel("Relative Humidity (%)", color=rh_color, fontsize=13, fontweight='bold')
    ax2b.tick_params(axis="y", labelcolor=rh_color)

    # 睡眠阴影
    if sleep_periods:
        for period in sleep_periods:
            sleep_start = pd.to_datetime(period["start"])
            sleep_end = pd.to_datetime(period["end"])
            if sleep_end >= start_time and sleep_start <= end_time:
                ax2.axvspan(max(sleep_start, start_time), min(sleep_end, end_time),
                           color=shade_color, alpha=0.3, linewidth=0,
                           label="Sleep" if period == sleep_periods[0] else "")

    ax2.set_title(f"Thermal Conditions - {date_label}", fontsize=14, fontweight='bold', pad=15)

    # X轴时间格式
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d %H:%M'))
    ax2.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=10)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2b.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=11)

    ax2.set_xlim(start_time, end_time)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    filename = f"ThermalConditions_{date_label.replace(' ', '_').replace('/', '-').replace(':', '-')}.png"
    out = os.path.join(OUTDIR, filename)
    plt.savefig(out, dpi=300, bbox_inches='tight')
    plt.show()
    print(f"已保存: {out}")


def plot_light(lys, start_time, end_time, date_label, sleep_periods=None):
    """绘制光照（单独一张图）"""
    if lys.empty:
        print("警告: LYS数据为空，跳过绘图")
        return
    
    # 直接使用原始数据，不做断线处理
    lys_plot = lys.copy()

    fig, ax = plt.subplots(figsize=(14, 5))

    lux_color = "tab:purple"
    medi_color = "tab:brown"
    shade_color = "lightgrey"

    # Lux
    ax.plot(lys_plot["timestamp"], lys_plot["lux"],
            label="lux", color=lux_color, linewidth=1.8)
    ax.set_ylabel("lux", color=lux_color, fontsize=13, fontweight='bold')
    ax.tick_params(axis="y", labelcolor=lux_color)
    ax.set_xlabel("Local time", fontsize=12, fontweight='bold')

    # mEDI
    ax2 = ax.twinx()
    ax2.plot(lys_plot["timestamp"], lys_plot["mEDI"],
             label="mEDI", color=medi_color, linewidth=1.8)
    ax2.set_ylabel("mEDI", color=medi_color, fontsize=13, fontweight='bold')
    ax2.tick_params(axis="y", labelcolor=medi_color)

    # 睡眠阴影
    if sleep_periods:
        for period in sleep_periods:
            sleep_start = pd.to_datetime(period["start"])
            sleep_end = pd.to_datetime(period["end"])
            if sleep_end >= start_time and sleep_start <= end_time:
                ax.axvspan(max(sleep_start, start_time), min(sleep_end, end_time),
                          color=shade_color, alpha=0.3, linewidth=0,
                          label="Sleep" if period == sleep_periods[0] else "")

    ax.set_title(f"Light Exposure - {date_label}", fontsize=14, fontweight='bold', pad=15)

    # X轴时间格式
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d %H:%M'))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=10)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=11)

    ax.set_xlim(start_time, end_time)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    filename = f"LightExposure_{date_label.replace(' ', '_').replace('/', '-').replace(':', '-')}.png"
    out = os.path.join(OUTDIR, filename)
    plt.savefig(out, dpi=300, bbox_inches='tight')
    plt.show()
    print(f"已保存: {out}")


# ========= 主程序 =========
if __name__ == "__main__":
    atmopro_path = find_file(["*ATMOPRO*.csv", "*atmopro*.csv"], required=True)
    lys_path = find_file(["*LYS*.csv", "*lys*.csv"], required=True)
    garmin_path = find_file(["*Garmin*.csv", "*garmin*.csv"], required=True)

    print("=" * 70)
    print("使用文件:")
    print("  ATMOPRO:", atmopro_path)
    print("  LYS    :", lys_path)
    print("  Garmin :", garmin_path)
    print("=" * 70)

    aq = load_atmopro(atmopro_path)
    lys = load_lys(lys_path)
    gar = load_garmin_table(garmin_path)

    gar_out = os.path.join(OUTDIR, "Garmin_sleep_summary.csv")
    gar.to_csv(gar_out, index=False)
    print(f"\n已保存Garmin汇总: {gar_out}")

    print("\n" + "=" * 70)
    print("原始数据范围:")
    quick_check("ATMOPRO", aq, "timestamp")
    quick_check("LYS", lys, "timestamp")
    print("=" * 70)

    if USE_FULL_DAYS:
        start_time = pd.to_datetime(f"{START_DATE} 00:00:00")
        end_time = pd.to_datetime(f"{END_DATE} 23:59:59")
        if START_DATE == END_DATE:
            date_label = START_DATE
        else:
            date_label = f"{START_DATE} to {END_DATE}"
    else:
        start_time = pd.to_datetime(START_DATETIME)
        end_time = pd.to_datetime(END_DATETIME)
        date_label = f"{START_DATETIME} to {END_DATETIME}"

    print(f"\n📅 选择的时间范围: {start_time} 到 {end_time}")
    print("=" * 70)

    print("\n过滤ATMOPRO数据:")
    aq_filtered = filter_by_time_range(aq, start_time, end_time)
    
    print("\n过滤LYS数据:")
    lys_filtered = filter_by_time_range(lys, start_time, end_time)
    
    print("=" * 70)

    if not aq_filtered.empty:
        aq_filtered.to_csv(os.path.join(OUTDIR, f"ATMOPRO_filtered_{date_label.replace(' ', '_').replace('/', '-').replace(':', '-')}.csv"), index=False)
    if not lys_filtered.empty:
        lys_filtered.to_csv(os.path.join(OUTDIR, f"LYS_filtered_{date_label.replace(' ', '_').replace('/', '-').replace(':', '-')}.csv"), index=False)

    sleep_to_plot = None
    if SHOW_SLEEP_SHADE and SLEEP_PERIODS:
        sleep_to_plot = SLEEP_PERIODS
        print(f"\n💤 睡眠阴影已启用，共 {len(SLEEP_PERIODS)} 个睡眠时间段")
        for i, period in enumerate(SLEEP_PERIODS, 1):
            print(f"   睡眠段 {i}: {period['start']} -> {period['end']}")
    
    print("\n生成图表...")
    plot_voc_pm25(aq_filtered, start_time, end_time, date_label, sleep_to_plot)
    plot_thermal(aq_filtered, start_time, end_time, date_label, sleep_to_plot)
    plot_light(lys_filtered, start_time, end_time, date_label, sleep_to_plot)
    
    print("\n✅ 完成！所有文件已保存到", OUTDIR, "文件夹")