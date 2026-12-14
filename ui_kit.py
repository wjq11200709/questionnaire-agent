"""页面设计系统：清爽浅色 · SVG图标 · 专业数据分析风格。

参考 SPSSAU / SPSSPRO 极简卡片式布局。
v2 增强：KPI 卡片加入图标、分区标题带图标、侧栏概览卡、图表学术标注容器。
v3 增强：Tab 标签带图标、Tab 视觉加粗放大、交互 hover 效果。
v4 增强：新增 title_inline 组件；多选 chip 配色统一为主色浅蓝。
"""

# ------------------------------------------------------------------ SVG 图标库
_ICON_SPARKLES = '<path d="M12 3l1.9 5.8L20 10l-6.1 1.2L12 17l-1.9-5.8L4 10l6.1-1.2z"/>'
_ICON_FLASK = '<path d="M9 3h6"/><path d="M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/><path d="M7 16h10"/>'

_FEATURE_ICONS = {
    "sparkles":   ("blue",   _ICON_SPARKLES),
    "flask":      ("green",  _ICON_FLASK),
    "layers":     ("purple", '<path d="M12 2l10 6-10 6L2 8z"/><path d="M2 14l10 6 10-6"/><path d="M2 18l10 6 10-6"/>'),
    "git-compare":("orange", '<circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M6 9v6a3 3 0 0 0 3 3h6"/><path d="M18 15V9a3 3 0 0 0-3-3H9"/>'),
    "activity":   ("pink",   '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>'),
    "bot":        ("teal",   '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>'),
    "chart":      ("blue",   '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>'),
    "pie":        ("blue",   '<path d="M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9z"/><path d="M21 12H12V3"/>'),
    "bar":        ("blue",   '<path d="M3 3v18h18"/><rect x="7" y="11" width="3" height="7"/><rect x="12" y="7" width="3" height="11"/><rect x="17" y="13" width="3" height="5"/>'),
    "target":     ("red",    '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>'),
    "shield":     ("blue",   '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>'),
    "users":      ("green",  '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>'),
    "data":       ("blue",   '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>'),
    "list":       ("blue",   '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>'),
    "grid":       ("teal",   '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>'),
    "download":   ("blue",   '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/>'),
    "info":       ("blue",   '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>'),
    "check":      ("green",  '<path d="M20 6L9 17l-5-5"/>'),
    "alert":      ("amber",  '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>'),
    "zap":        ("amber",  '<path d="M13 2L3 14h9l-1 8 10-12h-9z"/>'),
    "rocket":     ("teal",   '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>'),
    "🧹": ("blue",   _ICON_SPARKLES),
    "🧪": ("green",  _ICON_FLASK),
    "📐": ("purple", '<path d="M13.73 4a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M4 12h16"/>'),
    "🔀": ("orange", '<path d="m16 3 4 4-4 4"/><path d="M20 7H4"/><path d="m8 21-4-4 4-4"/><path d="M4 17h16"/>'),
    "📈": ("pink",   '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>'),
    "📉": ("pink",   '<polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/><polyline points="16 17 22 17 22 11"/>'),
    "🤖": ("teal",   '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>'),
    "📊": ("blue",   '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>'),
    "🧬": ("teal",   '<path d="m10 16 1.5 1.5"/><path d="m14 8-1.5-1.5"/><path d="M15 2c-1.798 1.998-2.518 3.995-2.807 5.993"/><path d="m16.5 10.5 1 1"/><path d="m17 6-2.891-2.891"/><path d="M2 15c6.667-6 13.333 0 20-6"/><path d="m20 9 .891.891"/><path d="M3.109 14.109 4 15"/><path d="m6.5 12.5 1 1"/><path d="m7 18 2.891 2.891"/><path d="M9 22c1.798-1.998 2.518-3.995 2.807-5.993"/>'),
    "🎯": ("red",    '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>'),
    "🔒": ("blue",   '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>'),
    "💡": ("amber",  '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>'),
    "⚡": ("amber",  '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>'),
    "🚀": ("teal",   '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>'),
}

_COLOR_VAR = {
    "blue": "#4A90D9", "green": "#3DBD9C", "purple": "#9B8DD6",
    "orange": "#F0A15F", "pink": "#E88BA8", "teal": "#45B8B0",
    "red": "#E86B6B", "amber": "#F0B34E",
    "indigo": "#6366F1", "rose": "#E11D48", "mint": "#3DBD9C", "lilac": "#9B8DD6",
}
_COLOR_BG = {
    "blue": "#EAF2FC", "green": "#E6F7F2", "purple": "#F2F0FA",
    "orange": "#FDF3EA", "pink": "#FCEFF4", "teal": "#E7F6F5",
    "red": "#FDEEEE", "amber": "#FEF6E6",
    "indigo": "#EEF0FF", "rose": "#FFF1F5", "mint": "#E6F7F2", "lilac": "#F2F0FA",
}


def _svg_icon(name, size=22):
    entry = _FEATURE_ICONS.get(name)
    if not entry:
        return f'<span style="font-size:{size*0.9}px;line-height:1;">{name}</span>', "blue"
    color_key, paths = entry
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{paths}</svg>'
    )
    return svg, color_key


def icon(name, size=18):
    svg, color_key = _svg_icon(name, size)
    color = _COLOR_VAR.get(color_key, "#4A90D9")
    return f'<span style="display:inline-flex;align-items:center;justify-content:center;color:{color};">{svg}</span>'


TAB_LABELS = [
    "🩺 数据质量",
    "🧪 量表质量",
    "📊 描述与相关",
    "🧩 分类与交叉",
    "🔀 差异与回归",
    "🤖 智能问答",
    "📄 报告导出",
]


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Noto+Sans+SC:wght@400;500;700;900&display=swap');

:root{
  --primary: #4A90D9;
  --primary-light: #E8F1FB;
  --primary-dark: #3570B8;
  --mint: #3DBD9C;
  --mint-light: #E6F7F2;
  --lilac: #9B8DD6;
  --lilac-light: #F2F0FA;

  --c-blue:   #4A90D9;   --c-blue-bg:   #EAF2FC;
  --c-green:  #3DBD9C;   --c-green-bg:  #E6F7F2;
  --c-purple: #9B8DD6;   --c-purple-bg: #F2F0FA;
  --c-orange: #F0A15F;   --c-orange-bg: #FDF3EA;
  --c-pink:   #E88BA8;   --c-pink-bg:   #FCEFF4;
  --c-teal:   #45B8B0;   --c-teal-bg:   #E7F6F5;
  --c-red:    #E86B6B;   --c-red-bg:    #FDEEEE;
  --c-amber:  #F0B34E;   --c-amber-bg:  #FEF6E6;
  --c-indigo: #6366F1;   --c-indigo-bg: #EEF0FF;
  --c-rose:   #E11D48;   --c-rose-bg:   #FFF1F5;

  --ink:    #1E293B;
  --ink-2:  #475569;
  --muted:  #7C8DA4;
  --faint:  #A8B8CC;
  --line:   #E8EDF5;
  --line-2: #F3F5FA;
  --bg:     #F7F8FC;
  --card:   #FFFFFF;

  --radius:    16px;
  --radius-sm: 10px;
  --radius-lg: 20px;
  --shadow-xs: 0 1px 3px rgba(74,144,217,.06);
  --shadow-sm: 0 2px 10px rgba(74,144,217,.08);
  --shadow-md: 0 6px 22px rgba(74,144,217,.12);
  --shadow-lg: 0 12px 36px rgba(74,144,217,.16);

  --accent-gradient: linear-gradient(90deg, #4A90D9 0%, #9B8DD6 50%, #3DBD9C 100%);
}

html, body, [class*="css"]{
  font-family: "Inter", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
  color: var(--ink-2);
  font-size: 16px;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}
[data-testid="stAppViewContainer"]{ background: var(--bg); }
[data-testid="stHeader"]{ background: transparent; }
[data-testid="stAppViewContainer"] > .main .block-container{
  max-width: 1280px; padding-top: 2rem; padding-bottom: 4rem;
}

.q-brand{
  display: flex; align-items: center; gap: .8rem;
  padding: .2rem 0 1rem 0; margin: 0 0 1.3rem 0;
  position: relative; border-bottom: 1px solid var(--line);
}
.q-brand::after{
  content: ""; position: absolute; left: 0; bottom: -1.5px;
  width: 56px; height: 3px; background: var(--accent-gradient);
  border-radius: 3px; box-shadow: 0 2px 8px rgba(74,144,217,.25);
}
.q-brand-mark{
  width: 42px; height: 42px; flex: 0 0 42px; border-radius: 12px;
  background: linear-gradient(135deg, #4A90D9 0%, #9B8DD6 100%);
  display: flex; align-items: center; justify-content: center;
  color: #fff; box-shadow: 0 4px 12px rgba(74,144,217,.24);
  position: relative; z-index: 1;
}
.q-brand-mark svg{ width: 22px; height: 22px; }
.q-brand-info{ min-width: 0; }
.q-brand-title{
  font-size: .98rem; font-weight: 800; color: var(--ink);
  letter-spacing: .2px; line-height: 1.3;
}
.q-brand-sub{
  display: flex; align-items: center;
  font-size: .76rem; color: var(--muted);
  margin-top: .22rem; font-weight: 500;
}
.q-status-dot{
  display: inline-block; width: 6px; height: 6px; border-radius: 50%;
  background: #22C55E; margin-right: 6px; flex: 0 0 6px;
  box-shadow: 0 0 0 0 rgba(34,197,94,.6);
  animation: q-status-pulse 2s ease-in-out infinite;
}
@keyframes q-status-pulse{
  0%{ box-shadow: 0 0 0 0 rgba(34,197,94,.55); }
  70%{ box-shadow: 0 0 0 6px rgba(34,197,94,0); }
  100%{ box-shadow: 0 0 0 0 rgba(34,197,94,0); }
}

.q-title{
  font-size: 2.05rem; font-weight: 900; letter-spacing: .3px; line-height: 1.25;
  background: linear-gradient(120deg, #1E3A8A 0%, #4A90D9 45%, #9B8DD6 100%);
  -webkit-background-clip: text; background-clip: text;
  -webkit-text-fill-color: transparent; margin: 0 0 .35rem 0;
}
.q-subtitle{
  color: var(--muted); font-size: 1rem; margin-bottom: 1.6rem;
  padding-bottom: 1rem; line-height: 1.65; position: relative;
  border-bottom: 1px solid var(--line);
}
.q-subtitle::after{
  content: ""; position: absolute; left: 0; bottom: -1.5px;
  width: 56px; height: 3px; background: var(--accent-gradient);
  border-radius: 3px; box-shadow: 0 2px 8px rgba(74,144,217,.25);
}

.q-card{
  background: var(--card); border: 1px solid var(--line);
  border-radius: var(--radius); padding: 1.35rem 1.5rem;
  box-shadow: var(--shadow-xs); margin-bottom: 1.2rem;
  transition: box-shadow .25s ease, border-color .25s ease;
}
.q-card:hover{ box-shadow: var(--shadow-sm); border-color: rgba(74,144,217,.2); }

.q-section{
  display: flex; align-items: flex-start; gap: .8rem;
  margin: 1.9rem 0 .9rem 0;
}
.q-section-bar{
  width: 5px; height: 1.6rem; border-radius: 6px;
  margin-top: .2rem; flex: 0 0 5px;
  background: linear-gradient(180deg, var(--primary), var(--mint));
  box-shadow: 0 2px 8px rgba(74,144,217,.3);
}
.q-section-title{
  font-size: 1.32rem; font-weight: 800; color: var(--ink);
  line-height: 1.4; letter-spacing: -.2px;
  display: flex; align-items: center; gap: .5rem;
}
.q-section-title .q-sec-ico{
  width: 30px; height: 30px; border-radius: 9px;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--primary-light); flex-shrink: 0;
}
.q-section-sub{ font-size: .88rem; color: var(--faint); margin-top: .2rem; }
.q-section-num{
  font-size: .76rem; font-weight: 800; color: var(--primary);
  background: var(--primary-light); border-radius: 999px;
  padding: .2rem .62rem; margin-left: .4rem; vertical-align: middle;
}

.q-title-inline{
  display: flex; align-items: center; gap: .6rem;
  font-size: 1.5rem; font-weight: 800; color: var(--ink);
  letter-spacing: -.2px; line-height: 1.4;
  margin: 1.8rem 0 .9rem 0;
}
.q-title-inline .q-ti-ico{
  width: 38px; height: 38px; border-radius: 11px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-teal-bg); color: var(--c-teal);
  box-shadow: 0 2px 8px rgba(69,184,176,.18);
}

.q-kpi-grid{
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem; margin: .5rem 0 1.4rem 0;
}
@media (max-width: 1100px){ .q-kpi-grid{ grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 600px){ .q-kpi-grid{ grid-template-columns: 1fr; } }
.q-kpi{
  background: var(--card); border: 1px solid var(--line);
  border-radius: 16px; padding: 1.15rem 1.25rem;
  box-shadow: var(--shadow-xs); position: relative; overflow: hidden;
  transition: all .25s ease;
}
.q-kpi:hover{
  transform: translateY(-3px); box-shadow: var(--shadow-md);
  border-color: rgba(74,144,217,.22);
}
.q-kpi::after{
  content: ""; position: absolute; right: -24px; top: -24px;
  width: 90px; height: 90px; border-radius: 50%;
  background: radial-gradient(circle at 30% 30%, rgba(74,144,217,.06), rgba(155,141,214,.03));
  transition: transform .35s ease;
}
.q-kpi:hover::after{ transform: scale(1.15); }
.q-kpi-head{ display: flex; align-items: center; gap: .5rem; margin-bottom: .45rem; }
.q-kpi-ico{
  width: 32px; height: 32px; border-radius: 9px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  background: var(--c-blue-bg); color: var(--c-blue);
}
.q-kpi-ico svg{ width: 18px; height: 18px; }
.q-kpi-label{ font-size: .85rem; color: var(--muted); font-weight: 600; }
.q-kpi-value{
  font-size: 1.95rem; font-weight: 900; color: var(--ink);
  line-height: 1.2; margin-top: .1rem; transition: color .25s ease;
}
.q-kpi-hint{ font-size: .8rem; color: var(--faint); margin-top: .25rem; }
.q-kpi.accent-green  .q-kpi-ico{ background: var(--c-green-bg); color: var(--c-green); }
.q-kpi.accent-green  .q-kpi-value{ color: var(--c-green); }
.q-kpi.accent-amber  .q-kpi-ico{ background: var(--c-amber-bg); color: var(--c-amber); }
.q-kpi.accent-amber  .q-kpi-value{ color: var(--c-amber); }
.q-kpi.accent-red    .q-kpi-ico{ background: var(--c-red-bg); color: var(--c-red); }
.q-kpi.accent-red    .q-kpi-value{ color: var(--c-red); }
.q-kpi.accent-blue   .q-kpi-ico{ background: var(--c-blue-bg); color: var(--c-blue); }
.q-kpi.accent-blue   .q-kpi-value{ color: var(--c-blue); }
.q-kpi.accent-purple .q-kpi-ico{ background: var(--c-purple-bg); color: var(--c-purple); }
.q-kpi.accent-purple .q-kpi-value{ color: var(--c-purple); }
.q-kpi.accent-teal   .q-kpi-ico{ background: var(--c-teal-bg); color: var(--c-teal); }
.q-kpi.accent-teal   .q-kpi-value{ color: var(--c-teal); }
.q-kpi.accent-indigo .q-kpi-ico{ background: var(--c-indigo-bg); color: var(--c-indigo); }
.q-kpi.accent-indigo .q-kpi-value{ color: var(--c-indigo); }

.q-badge{
  display: inline-flex; align-items: center; gap: .4rem;
  border-radius: 999px; padding: .36rem .92rem;
  font-size: .84rem; font-weight: 700;
  border: 1px solid transparent; line-height: 1.4;
}
.q-badge.ok      { background: #ECFDF5; color: #047857; border-color: #A7F3D0; }
.q-badge.warn    { background: #FFFBEB; color: #B45309; border-color: #FDE68A; }
.q-badge.err     { background: #FEF2F2; color: #B91C1C; border-color: #FECACA; }
.q-badge.info    { background: var(--primary-light); color: var(--primary-dark); border-color: #BFDBFE; }
.q-badge.neutral { background: #F1F5F9; color: #475569; border-color: #E2E8F0; }
.q-badge.mint    { background: var(--mint-light); color: #0F766E; border-color: #99F6E4; }
.q-badge.lilac   { background: var(--lilac-light); color: #6D28D9; border-color: #DDD6FE; }

.q-note{
  border-radius: 14px; padding: .9rem 1.15rem;
  font-size: .93rem; line-height: 1.65;
  border: 1px solid var(--line); background: #F8FAFC;
  color: var(--ink-2); margin: .8rem 0; box-shadow: var(--shadow-xs);
  display: flex; gap: .6rem; align-items: flex-start;
}
.q-note-icon{ flex-shrink: 0; margin-top: .1rem; width: 20px; height: 20px; }
.q-note.ok     { background: #ECFDF5; border-color: #A7F3D0; color: #065F46; }
.q-note.warn   { background: #FFFBEB; border-color: #FDE68A; color: #92400E; }
.q-note.err    { background: #FEF2F2; border-color: #FECACA; color: #991B1B; }
.q-note.info   { background: var(--primary-light); border-color: #BFDBFE; color: #1E40AF; }
.q-note.mint   { background: var(--mint-light); border-color: #99F6E4; color: #0F766E; }
.q-note b{ font-weight: 800; }
.q-note .q-note-body{ flex: 1; min-width: 0; }

.q-hero{
  position: relative; overflow: hidden; border-radius: var(--radius-lg);
  padding: 2.5rem 2.7rem; margin: .5rem 0 1.6rem 0;
  background: linear-gradient(135deg, #EBF2FC 0%, #F3F0FB 50%, #EBF7F3 100%);
  color: var(--ink); box-shadow: var(--shadow-sm);
  border: 1px solid rgba(74,144,217,.1);
}
.q-hero::before{
  content: ""; position: absolute; right: -60px; top: -80px;
  width: 280px; height: 280px; border-radius: 50%;
  background: radial-gradient(circle, rgba(74,144,217,.14) 0%, transparent 70%);
  animation: q-hero-glow-1 14s ease-in-out infinite;
}
.q-hero::after{
  content: ""; position: absolute; left: -40px; bottom: -80px;
  width: 220px; height: 220px; border-radius: 50%;
  background: radial-gradient(circle, rgba(61,189,156,.12) 0%, transparent 70%);
  animation: q-hero-glow-2 18s ease-in-out infinite;
}
@keyframes q-hero-glow-1{
  0%,100%{ transform: translate(0,0) scale(1); opacity: .8; }
  50%{ transform: translate(-24px,20px) scale(1.12); opacity: 1; }
}
@keyframes q-hero-glow-2{
  0%,100%{ transform: translate(0,0) scale(1); opacity: .7; }
  50%{ transform: translate(28px,-18px) scale(1.15); opacity: 1; }
}
.q-hero-title{
  font-size: 1.95rem; font-weight: 900; letter-spacing: .3px;
  position: relative; z-index: 1;
  background: linear-gradient(120deg, #1E3A8A 0%, #4A90D9 60%, #9B8DD6 100%);
  -webkit-background-clip: text; background-clip: text;
  -webkit-text-fill-color: transparent;
}
.q-hero-desc{
  font-size: 1.02rem; color: var(--ink-2); line-height: 1.75;
  max-width: 700px; margin-top: .8rem; position: relative; z-index: 1;
}
.q-hero-badges{
  margin-top: 1.4rem; display: flex; gap: .7rem; flex-wrap: wrap;
  position: relative; z-index: 1;
}
.q-hero-badge{
  background: rgba(255,255,255,.85); border: 1px solid rgba(74,144,217,.16);
  border-radius: 999px; padding: .42rem 1.05rem;
  font-size: .84rem; font-weight: 650; color: var(--primary-dark);
  backdrop-filter: blur(8px); box-shadow: var(--shadow-xs);
  transition: all .22s ease;
}
.q-hero-badge:hover{
  transform: translateY(-2px); box-shadow: var(--shadow-sm);
  background: #fff; border-color: rgba(74,144,217,.3);
}

.q-feature-grid{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 1rem; margin: .5rem 0 1.5rem 0;
}
.q-feature{
  background: var(--card); border: 1px solid var(--line);
  border-radius: 18px; padding: 1.5rem 1.55rem;
  box-shadow: var(--shadow-xs);
  transition: all .28s cubic-bezier(.4,0,.2,1);
  display: flex; flex-direction: column;
  animation: q-fade-in-up .55s cubic-bezier(.4,0,.2,1) both;
}
@keyframes q-fade-in-up{
  from{ opacity: 0; transform: translateY(10px); }
  to{ opacity: 1; transform: translateY(0); }
}
.q-feature:hover{
  transform: translateY(-4px); box-shadow: var(--shadow-md);
  border-color: rgba(74,144,217,.28);
}
.q-feature-icon-wrap{
  width: 52px; height: 52px; border-radius: 14px;
  display: flex; align-items: center; justify-content: center;
  margin-bottom: 1.05rem; border: 1px solid transparent;
  transition: all .28s cubic-bezier(.4,0,.2,1);
}
.q-feature-icon-wrap svg{ transition: transform .35s cubic-bezier(.34,1.56,.64,1); }
.q-feature:hover .q-feature-icon-wrap{ transform: scale(1.06); }
.q-feature:hover .q-feature-icon-wrap svg{ transform: rotate(-8deg) scale(1.1); }
.q-feature.color-blue   .q-feature-icon-wrap{ background: var(--c-blue-bg);   color: var(--c-blue);   border-color: rgba(74,144,217,.22); }
.q-feature.color-green  .q-feature-icon-wrap{ background: var(--c-green-bg);  color: var(--c-green);  border-color: rgba(61,189,156,.24); }
.q-feature.color-purple .q-feature-icon-wrap{ background: var(--c-purple-bg); color: var(--c-purple); border-color: rgba(155,141,214,.24); }
.q-feature.color-orange .q-feature-icon-wrap{ background: var(--c-orange-bg); color: var(--c-orange); border-color: rgba(240,161,95,.24); }
.q-feature.color-pink   .q-feature-icon-wrap{ background: var(--c-pink-bg);   color: var(--c-pink);   border-color: rgba(232,139,168,.24); }
.q-feature.color-teal   .q-feature-icon-wrap{ background: var(--c-teal-bg);   color: var(--c-teal);   border-color: rgba(69,184,176,.24); }
.q-feature.color-red    .q-feature-icon-wrap{ background: var(--c-red-bg);    color: var(--c-red);    border-color: rgba(232,107,107,.24); }
.q-feature.color-amber  .q-feature-icon-wrap{ background: var(--c-amber-bg);  color: var(--c-amber);  border-color: rgba(240,179,78,.24); }
.q-feature.color-indigo .q-feature-icon-wrap{ background: var(--c-indigo-bg); color: var(--c-indigo); border-color: rgba(99,102,241,.24); }
.q-feature.color-rose   .q-feature-icon-wrap{ background: var(--c-rose-bg);   color: var(--c-rose);   border-color: rgba(225,29,72,.24); }
.q-feature-title{ font-size: 1.08rem; font-weight: 800; color: var(--ink); margin-bottom: .42rem; }
.q-feature-desc{ font-size: .9rem; color: var(--muted); line-height: 1.65; }

.q-step{ display: flex; align-items: flex-start; gap: 1rem; padding: .6rem 0; }
.q-step-num{
  width: 34px; height: 34px; flex: 0 0 34px; border-radius: 11px;
  background: linear-gradient(135deg, var(--primary), var(--mint));
  color: #fff; font-weight: 800; font-size: .95rem;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 12px rgba(74,144,217,.24);
}
.q-step-text{ font-size: .98rem; color: var(--ink-2); line-height: 1.6; margin-top: 5px; font-weight: 500; }

.q-overview{
  background: linear-gradient(135deg, #fff 0%, #F8FAFF 100%);
  border: 1px solid var(--line); border-radius: 14px;
  padding: .9rem 1rem; margin-bottom: .8rem; box-shadow: var(--shadow-xs);
}
.q-overview-title{
  font-size: .8rem; font-weight: 700; color: var(--muted);
  margin-bottom: .5rem; display: flex; align-items: center; gap: .35rem;
}
.q-overview-row{
  display: flex; align-items: center; justify-content: space-between;
  padding: .28rem 0; font-size: .83rem;
}
.q-overview-row .q-ov-label{ color: var(--faint); }
.q-overview-row .q-ov-val{ font-weight: 700; color: var(--ink); }
.q-quality-bar{ height: 6px; border-radius: 3px; background: #E2E8F0; overflow: hidden; margin: .4rem 0; }
.q-quality-fill{ height: 100%; border-radius: 3px; background: linear-gradient(90deg, var(--primary), var(--mint)); }

.q-fig{
  background: var(--card); border: 1px solid var(--line);
  border-radius: var(--radius); padding: 1rem 1.1rem .7rem;
  box-shadow: var(--shadow-xs); margin: .8rem 0;
}
.q-fig-num{
  font-size: .78rem; font-weight: 700; color: var(--primary);
  margin-bottom: .35rem; letter-spacing: .3px;
}
.q-fig-source{
  font-size: .74rem; color: var(--faint); margin-top: .5rem;
  padding-top: .4rem; border-top: 1px dashed var(--line-2);
  font-style: italic;
}

[data-testid="stSidebar"]{
  background: #FFFFFF; border-right: 1px solid var(--line);
  box-shadow: 2px 0 16px rgba(74,144,217,.03);
}
[data-testid="stSidebar"] .block-container{ padding-top: 1.4rem; }

[data-testid="stMetric"]{
  background: var(--card); border: 1px solid var(--line);
  border-radius: 14px; padding: .85rem 1.05rem;
  box-shadow: var(--shadow-xs); margin-bottom: .7rem;
  transition: all .22s ease;
}
[data-testid="stMetric"]:hover{ box-shadow: var(--shadow-sm); transform: translateY(-2px); }
[data-testid="stMetricLabel"] p{ font-size: .88rem !important; color: var(--muted) !important; font-weight: 700 !important; }
[data-testid="stMetricValue"]{ font-size: 1.45rem !important; font-weight: 900 !important; color: var(--ink) !important; }

.stButton > button{
  border-radius: 12px; font-weight: 700; font-size: .93rem;
  border: 1px solid var(--line); transition: all .22s ease;
  background: #fff; color: var(--ink-2); box-shadow: var(--shadow-xs);
  padding: .5rem 1.15rem;
}
.stButton > button:hover{
  transform: translateY(-2px); box-shadow: 0 6px 18px rgba(74,144,217,.15);
  border-color: rgba(74,144,217,.32); color: var(--primary);
}
button[kind="primary"]{
  background: linear-gradient(135deg, var(--primary) 0%, var(--lilac) 100%) !important;
  color: #fff !important; border: none !important;
  box-shadow: 0 4px 14px rgba(74,144,217,.3) !important;
}
button[kind="primary"]:hover{ box-shadow: 0 6px 22px rgba(74,144,217,.4) !important; transform: translateY(-2px); }

[data-testid="stTabs"] [data-baseweb="tab-list"]{
  gap: .4rem;
  border-bottom: 1.5px solid var(--line);
  padding-bottom: 0;
  margin-bottom: .6rem;
}
[data-testid="stTabs"] [data-baseweb="tab"]{
  font-weight: 800;
  font-size: 1.18rem;
  line-height: 1.35;
  letter-spacing: .2px;
  padding: 1rem 1.4rem;
  border-radius: 12px 12px 0 0;
  color: var(--muted);
  background: transparent;
  transition: all .22s ease;
  height: auto;
}
[data-testid="stTabs"] [data-baseweb="tab"] p{
  font-size: 1.18rem !important;
  font-weight: 800 !important;
  line-height: 1.35 !important;
}
[data-testid="stTabs"] [data-baseweb="tab"]:hover{
  color: var(--primary);
  background: var(--primary-light);
}
[data-testid="stTabs"] [aria-selected="true"]{
  color: var(--primary) !important;
  background: var(--primary-light);
}
[data-testid="stTabs"] [aria-selected="true"] p{
  color: var(--primary) !important;
  font-weight: 900 !important;
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"]{
  background: linear-gradient(90deg, var(--primary), var(--mint)) !important;
  height: 3px;
  border-radius: 3px 3px 0 0;
}
[data-testid="stTabs"] [data-baseweb="tab-border"]{
  display: none;
}


/* ===== 多选标签：统一为主色浅蓝底 + 深蓝字，覆盖 baseweb 默认红底白字 ===== */
/* baseweb tag 本体 + 所有子元素，用极高优先级覆盖红色 */
[data-baseweb="tag"],
[data-baseweb="tag"] > *,
[data-baseweb="tag"] > * > *,
[data-baseweb="tag"] > * > * > *,
[data-baseweb="tag"] span,
[data-baseweb="tag"] div,
[data-baseweb="tag"] p,
[data-baseweb="tag"] [role="presentation"],
[data-baseweb="tag"] [class*="tag"],
[data-testid="stMultiSelect"] [data-baseweb="tag"],
[data-testid="stMultiSelect"] [data-baseweb="tag"] > *,
[data-testid="stMultiSelect"] [data-baseweb="tag"] > * > *,
[data-testid="stMultiSelect"] [data-baseweb="tag"] span,
[data-testid="stMultiSelect"] [data-baseweb="tag"] div,
[data-testid="stMultiSelect"] [data-baseweb="tag"] p,
[data-testid="stMultiSelect"] [data-baseweb="tag"] [role="presentation"],
[data-testid="stMultiSelect"] [data-baseweb="tag"] [class*="tag"],
[data-testid="stMultiSelect"] div[class*="tag"],
[data-testid="stMultiSelect"] span[class*="tag"],
[data-testid="stMultiSelect"] div[class*="SelectedValues"],
[data-testid="stMultiSelect"] span[class*="SelectedValues"] {
    background-color: var(--c-blue-bg, #EAF2FC) !important;
    background-image: none !important;
    background: var(--c-blue-bg, #EAF2FC) !important;
    color: var(--primary-dark, #3570B8) !important;
    border: 1px solid rgba(74,144,217,0.28) !important;
    border-radius: 8px !important;
    box-shadow: none !important;
}

/* baseweb tag 内部所有元素的背景清空 */
[data-baseweb="tag"] *,
[data-baseweb="tag"] svg,
[data-baseweb="tag"] svg path,
[data-baseweb="tag"] svg circle,
[data-baseweb="tag"] svg rect,
[data-baseweb="tag"] [data-baseweb="tag-close"],
[data-baseweb="tag"] [class*="close"],
[data-baseweb="tag"] button,
[data-baseweb="tag"] button > *,
[data-testid="stMultiSelect"] [data-baseweb="tag"] * {
    background-color: transparent !important;
    background-image: none !important;
    color: var(--primary-dark, #3570B8) !important;
    fill: var(--primary-dark, #3570B8) !important;
    stroke: var(--primary-dark, #3570B8) !important;
    border: none !important;
}

/* 关闭按钮（×）颜色 */
[data-baseweb="tag"] [data-baseweb="tag-close"]::before,
[data-baseweb="tag"] [data-baseweb="tag-close"]::after,
[data-baseweb="tag"] [data-baseweb="tag-close"] svg,
[data-baseweb="tag"] button::before,
[data-baseweb="tag"] button::after,
[data-baseweb="tag"] button svg,
[data-baseweb="tag"] [class*="close"]::before,
[data-baseweb="tag"] [class*="close"]::after,
[data-baseweb="tag"] [class*="close"] svg {
    background-color: transparent !important;
    color: var(--primary-dark, #3570B8) !important;
    fill: var(--primary-dark, #3570B8) !important;
    stroke: var(--primary-dark, #3570B8) !important;
}

/* 悬停状态 */
[data-baseweb="tag"]:hover,
[data-baseweb="tag"]:hover > *,
[data-baseweb="tag"]:hover > * > *,
[data-baseweb="tag"]:hover *,
[data-baseweb="tag"]:hover::before,
[data-baseweb="tag"]:hover::after,
[data-testid="stMultiSelect"] [data-baseweb="tag"]:hover,
[data-testid="stMultiSelect"] [data-baseweb="tag"]:hover > *,
[data-testid="stMultiSelect"] [data-baseweb="tag"]:hover * {
    background-color: #DCE9F8 !important;
    background-image: none !important;
    color: var(--primary-dark, #3570B8) !important;
}

/* baseweb 用 $accent 主题色给 tag 设背景，这里强制覆盖主题变量 */
[data-baseweb="tag"] {
    --bs-tag-background-color: var(--c-blue-bg, #EAF2FC) !important;
    --bs-tag-color: var(--primary-dark, #3570B8) !important;
    --bs-tag-font-color: var(--primary-dark, #3570B8) !important;
    --be-tag-background-color: var(--c-blue-bg, #EAF2FC) !important;
    --be-tag-color: var(--primary-dark, #3570B8) !important;
}

/* 选中态下的标签内文字（防止被 baseweb 的高优先级选择器覆盖成白色） */
[data-testid="stMultiSelect"] [data-baseweb="tag"] span,
[data-testid="stMultiSelect"] [data-baseweb="tag"] div,
[data-testid="stMultiSelect"] [data-baseweb="tag"] p,
[data-testid="stMultiSelect"] [data-baseweb="tag"] [class*="content"] {
    color: var(--primary-dark, #3570B8) !important;
    background-color: transparent !important;
}

/* ===== Streamlit DataFrame / Table → 三线表样式 ===== */
[data-testid="stDataFrame"]{
  border-radius: 8px; overflow: hidden;
  border-top: 2px solid #333 !important;
  border-bottom: 2px solid #333 !important;
  border-left: none !important; border-right: none !important;
  box-shadow: none;
}
[data-testid="stDataFrame"] [data-testid="stDataFrameResizable"] {
  border-left: none !important; border-right: none !important;
}
/* 表头行：底部加 1px 实线（三线表的中线） */
[data-testid="stDataFrame"] thead tr,
[data-testid="stDataFrame"] thead th {
  border-bottom: 1px solid #333 !important;
  border-left: none !important; border-right: none !important;
  background: #fff !important;
}
/* 数据行：无横线、无竖线 */
[data-testid="stDataFrame"] tbody tr,
[data-testid="stDataFrame"] tbody td,
[data-testid="stDataFrame"] tbody th {
  border: none !important;
  border-bottom: none !important;
}
/* st.table 渲染的 HTML 表也改成三线表 */
[data-testid="stTable"] table,
[data-testid="stTable"] thead tr,
[data-testid="stTable"] thead th {
  border-top: 2px solid #333 !important;
  border-bottom: 1px solid #333 !important;
  border-left: none !important; border-right: none !important;
}
[data-testid="stTable"] tbody tr,
[data-testid="stTable"] tbody td,
[data-testid="stTable"] tbody th {
  border: none !important;
}
[data-testid="stTable"] table {
  border-bottom: 2px solid #333 !important;
}

[data-testid="stExpander"]{
  border: 1px solid var(--line) !important; border-radius: 16px !important;
  box-shadow: var(--shadow-xs); background: #fff;
}
hr{ border-color: var(--line) !important; }

.q-footer{
  margin-top: 3rem; padding: 1.6rem 1rem; text-align: center;
  color: var(--faint); font-size: .86rem;
  border-top: 1px solid var(--line); line-height: 1.8;
}

@media screen and (min-width: 1600px){ html{ font-size: 108%; } }
@media (max-width: 700px){
  .q-title{ font-size: 1.6rem; }
  .q-hero{ padding: 1.6rem 1.5rem; }
  .q-kpi-value{ font-size: 1.5rem; }
  [data-testid="stTabs"] [data-baseweb="tab"]{ font-size: 1rem; padding: .75rem .9rem; }
  [data-testid="stTabs"] [data-baseweb="tab"] p{ font-size: 1rem !important; }
}

@media print{
  [data-testid="stSidebar"], [data-testid="stHeader"]{ display: none !important; }
  .q-card, .q-kpi{ box-shadow: none !important; border-color: #CBD5E1 !important; }
  body{ background: #fff !important; }
}

.q-bot-row{ display: flex; align-items: center; gap: 16px; width: 100%; margin: .5rem 0 1rem; }
.q-bot{ position: relative; width: 104px; height: 126px; flex: 0 0 104px; animation: q-float 3s ease-in-out infinite; }
.q-bot.thinking{ animation-duration: 1.1s; }
@keyframes q-float{ 0%,100%{ transform: translateY(0); } 50%{ transform: translateY(-5px); } }
.q-bot-antenna{ position: absolute; top: 8px; left: 50px; width: 4px; height: 14px; border: 2px solid #344055; border-radius: 4px; background: #F5F8FB; }
.q-bot-tip-circle{ position: absolute; bottom: 11px; left: -9px; width: 18px; height: 18px; border: 2px solid #344055; border-radius: 50%; background: radial-gradient(circle at 30% 28%, #FFF7C6 0 12%, #FFDA68 20%, #FFB949 100%); animation: q-glow 2s ease-in-out infinite; }
.q-bot.thinking .q-bot-tip-circle{ animation-duration: .6s; }
@keyframes q-glow{ 0%,100%{ box-shadow: 0 0 0 0 rgba(255,200,79,.25); } 50%{ box-shadow: 0 0 12px 4px rgba(255,200,79,.45); } }
.q-bot-head{ position: absolute; z-index: 2; top: 21px; left: 9px; width: 86px; height: 56px; box-sizing: border-box; border: 3px solid #344055; border-radius: 20px; background: linear-gradient(145deg, #C9E8FF, #70B7F3 78%); box-shadow: inset 3px 3px 0 rgba(255,255,255,.5), 0 4px 10px rgba(74,144,217,.15); }
.q-bot-head::before, .q-bot-head::after{ content: ""; position: absolute; z-index: -1; top: 18px; width: 9px; height: 20px; border: 2px solid #344055; border-radius: 3px; background: #9CCBF5; }
.q-bot-head::before{ left: -10px; }
.q-bot-head::after{ right: -10px; }
.q-bot-face{ position: absolute; inset: 8px 10px 7px; border: 2px solid #344055; border-radius: 14px; background: #FFFBEF; }
.q-bot-eye{ position: absolute; z-index: 1; top: 10px; width: 9px; height: 14px; background: #202632; border-radius: 50%; animation: q-blink 3.4s infinite; }
.q-bot-eye::after{ content: ""; position: absolute; top: 2px; left: 2px; width: 3px; height: 4px; border-radius: 50%; background: #fff; }
.q-bot-eye.left{ left: 14px; }
.q-bot-eye.right{ right: 14px; }
@keyframes q-blink{ 0%,46%,50%,100%{ transform: scaleY(1); } 48%{ transform: scaleY(.12); } }
.q-bot-cheek{ position: absolute; top: 24px; width: 12px; height: 6px; border-radius: 50%; background: #F7B7C5; opacity: .9; }
.q-bot-cheek.left{ left: 6px; }
.q-bot-cheek.right{ right: 6px; }
.q-bot-mouth{ position: absolute; bottom: 6px; left: 50%; transform: translateX(-50%); width: 11px; height: 6px; border: 2px solid #344055; border-top: 0; border-radius: 0 0 9px 9px; }
.q-bot-body{ position: absolute; z-index: 1; top: 70px; left: 26px; width: 52px; height: 39px; box-sizing: border-box; border: 3px solid #344055; border-radius: 10px 10px 15px 15px; background: linear-gradient(145deg, #B8DFFF, #67AFF0); }
.q-bot-chest{ position: absolute; inset: 8px 10px 6px; border: 2px solid #344055; border-radius: 7px; background: #A8D5FA; }
.q-bot-chest::after{ content: ""; position: absolute; top: 3px; left: 4px; width: 9px; height: 9px; border: 2px solid #344055; border-radius: 50%; background: #FFD463; }
.q-bot-arm{ position: absolute; top: 74px; width: 28px; height: 10px; box-sizing: border-box; border: 2px solid #344055; border-radius: 7px; background: repeating-linear-gradient(90deg, #F7F8F5 0 6px, #BBC5CE 6px 8px); }
.q-bot-arm.left{ left: 3px; transform: rotate(25deg); transform-origin: right center; }
.q-bot-arm.right{ right: 6px; transform: rotate(25deg); transform-origin: left center; }
.q-bot-hand{ position: absolute; top: -5px; width: 14px; height: 14px; border: 2px solid #344055; border-radius: 45% 45% 50% 50%; background: #8CC9FA; }
.q-bot-arm.left .q-bot-hand{ left: -8px; }
.q-bot-arm.right .q-bot-hand{ right: -8px; }
.q-bot-foot{ position: absolute; z-index: 0; bottom: 2px; width: 22px; height: 14px; border: 2px solid #344055; border-radius: 6px 6px 10px 10px; background: #79BAF0; }
.q-bot-foot.left{ left: 29px; }
.q-bot-foot.right{ right: 29px; }
.q-bot-bubble{ box-sizing: border-box; flex: 1 1 480px; min-width: 0; max-width: 660px; min-height: 66px; padding: .9rem 1.2rem; border: 1.5px solid var(--line); border-radius: 16px 16px 16px 5px; background: #fff; box-shadow: var(--shadow-xs); display: grid; align-items: center; }
.q-bot-line{ grid-area: 1/1; min-width: 0; white-space: normal; overflow-wrap: anywhere; line-height: 1.6; font-size: .94rem; color: var(--ink-2); font-weight: 500; opacity: 0; pointer-events: none; }
.q-bot-line.t1{ animation: q-cycle 12s infinite both; }
.q-bot-line.t2{ animation: q-cycle 12s infinite 4s both; }
.q-bot-line.t3{ animation: q-cycle 12s infinite 8s both; }
@keyframes q-cycle{
  0%{ opacity: 0; }
  8%{ opacity: 1; }
  28%{ opacity: 1; }
  36%{ opacity: 0; }
  100%{ opacity: 0; }
}
.q-bot-bubble.thinking{ display: flex; align-items: center; }
.q-bot-dots{ display: inline-flex; gap: 5px; margin-left: 10px; }
.q-bot-dots span{ width: 6px; height: 6px; background: var(--primary); border-radius: 50%; animation: q-bounce 1.2s ease-in-out infinite; }
.q-bot-dots span:nth-child(2){ animation-delay: .15s; }
.q-bot-dots span:nth-child(3){ animation-delay: .3s; }
@keyframes q-bounce{ 0%,60%,100%{ transform: translateY(0); opacity: .5; } 30%{ transform: translateY(-6px); opacity: 1; } }
</style>
"""


def brand(title="问卷智能分析 Agent", subtitle="数据本地处理 · 不上传云端", icon="chart"):
    svg, _ = _svg_icon(icon, size=22)
    return f"""
<div class="q-brand">
  <div class="q-brand-mark">{svg}</div>
  <div class="q-brand-info">
    <div class="q-brand-title">{title}</div>
    <div class="q-brand-sub"><span class="q-status-dot"></span>{subtitle}</div>
  </div>
</div>
"""


def kpi_grid(items):
    cards = []
    for item in items:
        label, value = item[0], item[1]
        hint = item[2] if len(item) > 2 else ""
        accent = item[3] if len(item) > 3 else ""
        ico = item[4] if len(item) > 4 else ""
        cls = f"q-kpi accent-{accent}" if accent else "q-kpi"
        hint_html = f'<div class="q-kpi-hint">{hint}</div>' if hint else ""
        ico_html = ""
        if ico:
            svg, _ = _svg_icon(ico, size=18)
            ico_html = f'<div class="q-kpi-ico">{svg}</div>'
        cards.append(
            f'<div class="{cls}">'
            f'<div class="q-kpi-head">{ico_html}<div class="q-kpi-label">{label}</div></div>'
            f'<div class="q-kpi-value">{value}</div>{hint_html}</div>'
        )
    return f'<div class="q-kpi-grid">{"".join(cards)}</div>'


def section(title, subtitle=None, index=None, ico=None):
    num = f'<span class="q-section-num">{index}</span>' if index else ""
    sub = f'<div class="q-section-sub">{subtitle}</div>' if subtitle else ""
    ico_html = ""
    if ico:
        svg, _ = _svg_icon(ico, size=18)
        ico_html = f'<span class="q-sec-ico">{svg}</span>'
    return f"""
<div class="q-section">
  <div class="q-section-bar"></div>
  <div>
    <div class="q-section-title">{ico_html}{title}{num}</div>{sub}
  </div>
</div>
"""


def title_inline(title, ico=None):
    ico_html = ""
    if ico:
        svg, _ = _svg_icon(ico, size=22)
        ico_html = f'<span class="q-ti-ico">{svg}</span>'
    return f'<div class="q-title-inline">{ico_html}<span>{title}</span></div>'


def badge(text, kind="info"):
    return f'<span class="q-badge {kind}">{text}</span>'


def note(text, kind="info"):
    ico_map = {"ok": "check", "warn": "alert", "err": "alert", "info": "info", "mint": "info"}
    ico_name = ico_map.get(kind, "info")
    svg, _ = _svg_icon(ico_name, size=18)
    return f'<div class="q-note {kind}"><span class="q-note-icon">{svg}</span><span class="q-note-body">{text}</span></div>'


def hero(title, desc, badges=()):
    badge_html = "".join(f'<span class="q-hero-badge">{b}</span>' for b in badges)
    return f"""
<div class="q-hero">
  <div class="q-hero-title">{title}</div>
  <div class="q-hero-desc">{desc}</div>
  <div class="q-hero-badges">{badge_html}</div>
</div>
"""


def feature_grid(features):
    cards = []
    for idx, f in enumerate(features):
        ico, title, desc = f[0], f[1], f[2]
        color = f[3] if len(f) > 3 else None
        svg, svg_color = _svg_icon(ico, size=24)
        color = color or svg_color
        delay = idx * 0.06
        cards.append(
            f'<div class="q-feature color-{color}" style="animation-delay:{delay}s">'
            f'<div class="q-feature-icon-wrap">{svg}</div>'
            f'<div class="q-feature-title">{title}</div>'
            f'<div class="q-feature-desc">{desc}</div></div>'
        )
    return f'<div class="q-feature-grid">{"".join(cards)}</div>'


def steps(items):
    rows = "".join(
        f'<div class="q-step"><div class="q-step-num">{n}</div>'
        f'<div class="q-step-text">{t}</div></div>'
        for n, t in items
    )
    return f'<div>{rows}</div>'


def overview_card(title, rows, quality=None):
    row_html = "".join(
        f'<div class="q-overview-row"><span class="q-ov-label">{lbl}</span><span class="q-ov-val">{val}</span></div>'
        for lbl, val in rows
    )
    svg, _ = _svg_icon("data", size=14)
    quality_html = ""
    if quality is not None:
        quality_html = (
            f'<div class="q-quality-bar"><div class="q-quality-fill" style="width:{quality}%"></div></div>'
            f'<div class="q-overview-row"><span class="q-ov-label">数据质量</span><span class="q-ov-val">{quality} 分</span></div>'
        )
    return f"""
<div class="q-overview">
  <div class="q-overview-title">{svg}{title}</div>
  {row_html}{quality_html}
</div>
"""


def fig_caption(fig_num, source=None):
    num_html = f'<div class="q-fig-num">图 {fig_num}</div>'
    src_html = f'<div class="q-fig-source">数据来源：{source}</div>' if source else ""
    return f'<div class="q-fig">{num_html}{src_html}</div>'


def footer(text="问卷数据智能分析与质量诊断 Agent · 本地运行 · 数据不会离开你的电脑"):
    return f'<div class="q-footer">{text}</div>'


BOT_IDLE = """
<div class="q-bot-row">
  <div class="q-bot">
    <div class="q-bot-antenna"><span class="q-bot-tip-circle"></span></div>
    <div class="q-bot-head"><div class="q-bot-face"><span class="q-bot-eye left"></span><span class="q-bot-eye right"></span><span class="q-bot-cheek left"></span><span class="q-bot-cheek right"></span><div class="q-bot-mouth"></div></div></div>
    <div class="q-bot-body"><span class="q-bot-chest"></span></div>
    <div class="q-bot-arm left"><span class="q-bot-hand"></span></div><div class="q-bot-arm right"><span class="q-bot-hand"></span></div>
    <div class="q-bot-foot left"></div><div class="q-bot-foot right"></div>
  </div>
  <div class="q-bot-bubble">
    <span class="q-bot-line t1">你好，我是小析——把你的想法变成可运行的分析</span>
    <span class="q-bot-line t2">试试：各题均值分布画堆叠图</span>
    <span class="q-bot-line t3">试试：不同性别的满意度差异</span>
  </div>
</div>
"""

BOT_THINKING = """
<div class="q-bot-row">
  <div class="q-bot thinking">
    <div class="q-bot-antenna"><span class="q-bot-tip-circle"></span></div>
    <div class="q-bot-head"><div class="q-bot-face"><span class="q-bot-eye left"></span><span class="q-bot-eye right"></span><span class="q-bot-cheek left"></span><span class="q-bot-cheek right"></span><div class="q-bot-mouth"></div></div></div>
    <div class="q-bot-body"><span class="q-bot-chest"></span></div>
    <div class="q-bot-arm left"><span class="q-bot-hand"></span></div><div class="q-bot-arm right"><span class="q-bot-hand"></span></div>
    <div class="q-bot-foot left"></div><div class="q-bot-foot right"></div>
  </div>
  <div class="q-bot-bubble thinking">
    <span class="q-bot-line">正在思考你的问题</span>
    <span class="q-bot-dots"><span></span><span></span><span></span></span>
  </div>
</div>
"""