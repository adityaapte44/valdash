"""Static single-file HTML report: open locally or host on GitHub Pages.

Dark esports stat-site layout (design/SPEC.md sections c/d). Pure HTML/CSS plus a few lines of vanilla JS for
the player switcher; without JS every player panel is shown stacked. All data text is escaped.
"""
from __future__ import annotations

import html
import math
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import figures as F
from . import theme as T
from .pipeline import Results

e = html.escape
C = T.C
NOPCT = '<span class="nopct">no percentile</span>'
TIER_CLS = {"Elite": "elite", "Strong": "strong", "Above avg": "above", "Below avg": "below", "Low": "low"}

GLOSSARY = [
    ("ADR", "Average damage per round."),
    ("K/D", "Kills divided by deaths."),
    ("KAST", "Share of rounds with a Kill, Assist, Survival or being Traded."),
    ("HS% (shrunk)", "Share of hits that landed on the head, pulled toward the population average with a beta prior "
                     "so small samples don't rank on luck. Hit placement, not hits per shot."),
    ("Opening duel win %", "First kills / (first kills + first deaths) of the round."),
    ("Duel conversion", "Share of one-on-one engagements the player won."),
    ("Refrag latency", "Time from a teammate's death to the trade kill. A proxy that mixes reaction time with positioning."),
    ("Traded-death %", "Share of a player's deaths avenged within the trade window."),
    ("Isolated-death %", "Share of deaths with no living teammate within 1500 map units. Lower is better."),
    ("Percentile", "Rank against every player in the sample with enough rounds; 'Top 12%' means better than 88%."),
    ("Composite scores", "Aim, Engagement speed and Coordination average their component percentiles with equal "
                         "weights. The weights are a design choice, not a standard."),
]

CSS = """
:root{--bg-0:#0B0F17;--bg-1:#0F1520;--surface:#131A26;--surface-2:#1A2232;--border:#263043;--border-strong:#34405A;
--text:#ECE8E1;--text-2:#A7B0C0;--muted:#8590A3;--accent:#FF5468;--accent-soft:rgba(255,84,104,.14);
--win:#35D49A;--win-soft:rgba(53,212,154,.10);--loss:#FF6B6B;--loss-soft:rgba(255,107,107,.10);--draw:#8C96A8;
--notice-bg:rgba(242,193,78,.10);--notice-border:#F2C14E;--r-sm:4px;--r-md:8px;--r-lg:12px;
--f-display:%(display)s;--f-body:%(body)s;--f-mono:%(mono)s}
*{box-sizing:border-box}
html{background:var(--bg-0);color-scheme:dark}
body{margin:0;background:var(--bg-0);color:var(--text);font:400 14px/22px var(--f-body);-webkit-font-smoothing:antialiased}
a{color:inherit}
a:focus-visible,button:focus-visible,summary:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.wrap{max-width:1200px;margin:0 auto;padding:0 24px}
.num,td.n,th.n{font-variant-numeric:tabular-nums}
.sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.mono,code{font-family:var(--f-mono);font-size:12px}
code{background:var(--surface-2);border:1px solid var(--border);border-radius:var(--r-sm);padding:1px 5px;color:var(--text)}
.muted{color:var(--muted)}
/* notices */
.banner{display:flex;gap:10px;align-items:flex-start;margin:16px 0 0;padding:10px 14px;background:var(--notice-bg);
 border:1px solid rgba(242,193,78,.25);border-left:4px solid var(--notice-border);border-radius:var(--r-md);color:var(--text);font-size:13px}
.banner .ic{color:var(--notice-border);font-weight:700}
.proxy{display:flex;gap:10px;align-items:flex-start;background:var(--surface-2);border:1px dashed var(--border-strong);
 border-radius:var(--r-md);padding:10px 12px;color:var(--text-2);font-size:13px;line-height:20px;margin:0 0 12px}
.pchip{display:inline-block;font:600 10px/14px var(--f-body);letter-spacing:.06em;color:var(--muted);border:1px solid var(--muted);
 border-radius:var(--r-sm);padding:0 4px;vertical-align:middle;white-space:nowrap}
/* top bar */
.topbar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px;padding:16px 0;border-bottom:1px solid var(--border)}
.brand{display:flex;align-items:center;gap:10px;font:700 26px/1 var(--f-display);letter-spacing:.04em;text-transform:lowercase}
.brand::before{content:"";width:4px;height:22px;background:var(--accent);border-radius:2px}
.sample{font:600 11px/14px var(--f-body);color:var(--notice-border);border:1px solid rgba(242,193,78,.5);border-radius:999px;padding:2px 8px;letter-spacing:.06em}
.meta{color:var(--muted);font-size:12px;text-align:right}
.meta b{color:var(--text-2);font-weight:500}
/* bands + section headers */
.band{padding:40px 0}
.band.alt{background:var(--bg-1);border-top:1px solid var(--border);border-bottom:1px solid var(--border)}
.sh{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 6px}
.sh h2{display:flex;align-items:center;gap:10px;margin:0;font:700 26px/32px var(--f-display);text-transform:uppercase;letter-spacing:.04em}
.sh h2::before{content:"";flex:none;width:4px;height:20px;background:var(--accent);border-radius:2px}
.sh .shm{margin-left:auto;color:var(--muted);font-size:12px}
.lede{max-width:72ch;color:var(--text-2);margin:0 0 16px}
.rule{border:0;border-top:1px solid var(--border);margin:0 0 24px}
h3{font:600 18px/24px var(--f-display);text-transform:uppercase;letter-spacing:.06em;margin:0 0 12px;color:var(--text)}
.cap{color:var(--muted);font-size:12px;line-height:18px;margin:8px 0 0}
/* cards */
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);padding:20px}
.squad-card{display:grid;grid-template-columns:1fr auto;gap:16px 24px;align-items:end;margin-top:24px}
.kicker{font:600 13px/16px var(--f-display);letter-spacing:.1em;text-transform:uppercase;color:var(--accent);margin:0 0 4px}
.title{font:700 40px/44px var(--f-display);text-transform:uppercase;letter-spacing:.02em;margin:0}
.sub{color:var(--text-2);margin:6px 0 0}
.chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.chip{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 9px 0 4px;background:var(--surface-2);border:1px solid var(--border);
 border-radius:999px;font-size:12px;line-height:1;color:var(--text-2);white-space:nowrap}
.chip.plain{padding:0 9px}
.mono-c{display:inline-grid;place-items:center;width:16px;height:16px;border-radius:50%%;font:700 9px/1 var(--f-body);color:var(--text);letter-spacing:0}
.mono-sq{border-radius:3px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%%;flex:none}
.glyph{font-size:10px;color:var(--text-2)}
/* tiles */
.tiles{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}
.tiles.small{grid-template-columns:repeat(4,1fr);margin-top:12px}
.tiles.four{grid-template-columns:repeat(4,1fr)}
.tile{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-md);padding:14px 16px;min-height:104px;display:flex;flex-direction:column;gap:4px;min-width:0}
.tile:hover{background:var(--surface-2)}
.tl{font:600 13px/16px var(--f-display);letter-spacing:.08em;text-transform:uppercase;color:var(--muted);display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.tl abbr{text-decoration:none;cursor:help}
.tv{font:600 34px/36px var(--f-display);color:var(--text);font-variant-numeric:tabular-nums;white-space:nowrap}
.tv small{font:500 16px/1 var(--f-display);color:var(--muted);margin-left:3px}
.tiles.small .tv{font-size:26px;line-height:28px}.tiles.small .tile{min-height:88px}
.ts{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;font-size:12px;line-height:18px;color:var(--muted)}
/* badges */
.badge{display:inline-block;font:600 11px/14px var(--f-body);padding:2px 7px;border-radius:999px;white-space:nowrap;font-variant-numeric:tabular-nums}
.t-elite{color:#F2C14E;background:rgba(242,193,78,.14);border:1px solid rgba(242,193,78,.4)}
.t-strong{color:#A594FF;background:rgba(165,148,255,.14);border:1px solid rgba(165,148,255,.4)}
.t-above{color:#5CC8FF;background:rgba(92,200,255,.12);border:1px solid rgba(92,200,255,.4)}
.t-below{color:#8C96A8;border:1px solid transparent;background:rgba(140,150,168,.08)}
.t-low{color:#8C96A8;border:1px dashed #8C96A8}
.tc-elite{color:#F2C14E}.tc-strong{color:#A594FF}.tc-above{color:#5CC8FF}.tc-below,.tc-low{color:#8C96A8}
/* tables */
.tbl-wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg)}
.tbl-scroll{position:relative}
.tbl-scroll::after{content:"";position:absolute;top:1px;right:1px;bottom:1px;width:36px;pointer-events:none;opacity:0;border-radius:0 var(--r-lg) var(--r-lg) 0;background:linear-gradient(90deg,rgba(19,26,38,0),rgba(19,26,38,.95) 70%%);transition:opacity .15s}
.tbl-scroll.ovf:not(.end)::after{opacity:1}
.scroll-hint{display:none;align-items:center;gap:6px;justify-content:flex-end;color:var(--muted);font-size:11px;line-height:16px;letter-spacing:.06em;text-transform:uppercase;margin:0 0 6px}
.scroll-hint::after{content:"→";color:var(--accent);font-size:13px}
.scroll-hint.ovf{display:flex}
table{border-collapse:collapse;width:100%%;font-size:13px;line-height:20px}
th{font:600 12px/16px var(--f-display);letter-spacing:.06em;text-transform:uppercase;color:var(--muted);background:var(--surface-2);
 padding:10px 12px;text-align:left;white-space:nowrap;border-bottom:1px solid var(--border)}
td{padding:9px 12px;border-bottom:1px solid var(--border);color:var(--text-2);white-space:nowrap}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:var(--surface-2)}
th.n,td.n{text-align:right}
td.best{color:var(--text);font-weight:600}
.pname{display:inline-flex;align-items:center;gap:8px;color:var(--text);font-weight:600;text-decoration:none}
.pname:hover{color:var(--accent)}
.grp{border-left:1px solid var(--border)}
/* player switcher */
.tabbar{position:sticky;top:0;z-index:20;background:rgba(11,15,23,.94);backdrop-filter:blur(6px);border-bottom:1px solid var(--border);margin:0 -24px 24px;padding:0 24px}
.tablist{display:flex;gap:4px;overflow-x:auto;scrollbar-width:thin}
.tab{display:inline-flex;align-items:center;gap:8px;padding:12px 14px 10px;border-bottom:2px solid transparent;text-decoration:none;
 font:600 15px/18px var(--f-display);letter-spacing:.06em;text-transform:uppercase;color:var(--text-2);white-space:nowrap;border-radius:var(--r-sm) var(--r-sm) 0 0}
.tab:hover{color:var(--text);background:var(--surface)}
.tab[aria-selected=true]{color:var(--text);background:var(--accent-soft);border-bottom-color:var(--accent)}
.tab .ag{font:500 11px/1 var(--f-body);color:var(--muted);text-transform:none;letter-spacing:0}
.ppanel{margin-bottom:48px}
.js .ppanel{display:none}.js .ppanel.active{display:block}
/* profile header */
.ph{position:relative;background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);overflow:hidden}
.ph::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--pc)}
.ph-top{display:grid;grid-template-columns:64px 1fr auto;gap:20px;align-items:center;padding:24px 24px 20px 28px}
.avatar{width:64px;height:64px;border-radius:var(--r-md);display:grid;place-items:center;font:700 28px/1 var(--f-display);color:var(--pc);background:var(--pc-soft);border:1px solid var(--pc-line)}
.pn{font:700 32px/36px var(--f-display);text-transform:uppercase;letter-spacing:.03em;margin:0 0 8px;color:var(--text)}
.pn .tag{color:var(--muted);font-weight:500;font-size:20px;letter-spacing:0;text-transform:none;margin-left:4px}
.window{display:flex;gap:6px;align-self:start}
.ph-strip{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--border)}
.ph-strip>div{padding:12px 20px 12px 28px;border-left:1px solid var(--border)}
.ph-strip>div:first-child{border-left:0}
.ph-strip .k{font:600 12px/16px var(--f-display);letter-spacing:.08em;text-transform:uppercase;color:var(--muted);display:flex;align-items:center;gap:6px}
.ph-strip .v{font:600 24px/28px var(--f-display);color:var(--text);font-variant-numeric:tabular-nums}
.msub{display:none;font-size:11px;line-height:14px;color:var(--muted)}
.nopct{font:400 11px/14px var(--f-body);letter-spacing:0;text-transform:none;color:var(--muted)}
/* hero cards + meters */
.heroes{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:12px 0 4px}
.hero{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-md);padding:16px 18px}
.hero .row{display:flex;align-items:flex-end;justify-content:space-between;gap:8px}
.hero .hv{font:600 56px/56px var(--f-display);font-variant-numeric:tabular-nums}
.hero .hv small{font-size:18px;color:var(--muted);margin-left:2px}
.hero .what{color:var(--muted);font-size:12px;line-height:18px;margin-top:8px}
.meter{margin-top:12px}
.meter .lab{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--text-2);margin-bottom:5px}
.meter .lab span:last-child{font-variant-numeric:tabular-nums;color:var(--muted)}
.track{position:relative;height:6px;border-radius:var(--r-sm);background:var(--surface-2);background-image:linear-gradient(90deg,transparent calc(25%% - 1px),var(--border-strong) 0,var(--border-strong) 25%%,transparent 0,transparent calc(50%% - 1px),var(--border-strong) 0,var(--border-strong) 50%%,transparent 0,transparent calc(75%% - 1px),var(--border-strong) 0,var(--border-strong) 75%%,transparent 0)}
.fill{position:absolute;left:0;top:0;bottom:0;border-radius:var(--r-sm);box-shadow:inset -2px 0 0 var(--text-2)}
.sub-h{margin:28px 0 12px}
/* two-col */
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;align-items:start}
.acc{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;justify-items:start}
.acc svg{width:100%%;max-width:300px;height:auto;display:block}
.acc .note{font-size:12px;line-height:18px;color:var(--muted)}
.acc .shrunk{display:flex;flex-wrap:wrap;gap:6px;align-items:center;color:var(--text-2);font-size:13px;margin-bottom:8px}
.ubar{height:4px;border-radius:2px;background:var(--surface-2);margin-top:4px;overflow:hidden;min-width:60px}
.ubar i{display:block;height:100%%;border-radius:2px}
details.more summary{cursor:pointer;color:var(--text-2);font-size:12px;padding:8px 12px;list-style:none}
details.more summary::-webkit-details-marker{display:none}
details.more summary::before{content:"+ ";color:var(--accent)}
details.more[open] summary::before{content:"− "}
.ci{color:var(--muted);font-size:11px;margin-left:4px}
/* engagement speed */
.speed{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.speed .meter{margin-top:0}
/* match history */
.mh{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);overflow:hidden}
.mrow{display:grid;grid-template-columns:150px minmax(150px,1.3fr) minmax(110px,1fr) 110px 64px 64px 64px 56px;gap:12px;align-items:center;
 min-height:60px;padding:8px 16px 8px 14px;border-bottom:1px solid var(--border);border-left:4px solid var(--draw)}
.mh.squad .mrow{grid-template-columns:150px minmax(150px,1.3fr) minmax(130px,1fr) 120px 72px 64px}
.mrow:last-child{border-bottom:0}
.mrow.w{border-left-color:var(--win);background:linear-gradient(90deg,rgba(53,212,154,.07),transparent 40%%)}
.mrow.l{border-left-color:var(--loss);background:linear-gradient(90deg,rgba(255,107,107,.07),transparent 40%%)}
.mrow.hd{min-height:0;padding-top:8px;padding-bottom:8px;background:var(--surface-2);border-left-color:var(--surface-2);
 font:600 12px/16px var(--f-display);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.res{display:flex;align-items:center;gap:10px}
.wl{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:var(--r-sm);font:700 13px/1 var(--f-body);color:var(--bg-0)}
.wl.w{background:var(--win)}.wl.l{background:var(--loss)}.wl.d{background:var(--draw)}
.score{font:600 22px/1 var(--f-display);font-variant-numeric:tabular-nums;color:var(--text)}
.score .opp{color:var(--muted)}
.map{display:flex;align-items:center;gap:10px;min-width:0}
.mapmono{flex:none;display:grid;place-items:center;width:34px;height:34px;border-radius:var(--r-sm);font:700 13px/1 var(--f-display);letter-spacing:.04em}
.map>div>b{display:block;color:var(--text);font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.map>div>span{display:block;color:var(--muted);font-size:12px;line-height:16px}
.kda{font-variant-numeric:tabular-nums;color:var(--text)}
.kda span{display:block;font-size:12px;line-height:16px;color:var(--muted)}
.kda .lo{color:var(--text-2)}
.mrow .n{text-align:right;font-variant-numeric:tabular-nums;color:var(--text-2)}
.mrow .n small{display:none}
.place{justify-self:end;font:600 11px/14px var(--f-body);padding:2px 8px;border-radius:999px;border:1px solid var(--border-strong);color:var(--text-2)}
.place.mvp{color:#F2C14E;border-color:rgba(242,193,78,.5);background:rgba(242,193,78,.12)}
.mrow .kda .mob{display:none}
/* charts */
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.charts .wide{grid-column:1/-1}
.panel{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);padding:16px 16px 12px;min-width:0}
.panel h3{margin-bottom:4px}
.panel .pcap{color:var(--muted);font-size:12px;line-height:18px;margin:0 0 8px}
.chart{position:relative;width:100%%}
.chart .fallback{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;text-align:center;padding:16px 24px;
 color:var(--muted);font-size:13px;border:1px dashed var(--border-strong);border-radius:var(--r-md);background:repeating-linear-gradient(135deg,var(--surface),var(--surface) 10px,var(--surface-2) 10px,var(--surface-2) 20px)}
.chart .plotly-graph-div{position:relative;z-index:1}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;margin:4px 0 10px;font-size:12px;color:var(--text-2)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.lg{display:inline-block;width:10px;height:10px;border-radius:50%%}
.lg.hollow{background:transparent!important;border:2px solid var(--text-2)}
.lg.ring{width:14px;height:14px;background:transparent!important;border:1px solid var(--text)}
.lg.bar{width:3px;height:14px;border-radius:1px}
.lg.sq{border-radius:2px;width:8px;height:14px}
.mhead{display:flex;flex-wrap:wrap;gap:12px 20px;align-items:center;margin-bottom:12px}
.mhead .score{font-size:34px}
/* model check */
.verdict{display:inline-block;font:600 11px/14px var(--f-body);padding:2px 9px;border-radius:999px;text-transform:uppercase;letter-spacing:.06em}
.v-strong{color:#2EC4A0;border:1px solid #2EC4A0}.v-moderate{color:#5CC8FF;border:1px solid #5CC8FF}.v-weak{color:#8C96A8;border:1px dashed #8C96A8}
.rho{display:inline-flex;align-items:center;gap:8px;justify-content:flex-end}
.rho .ubar{width:80px;margin:0}
/* footer */
footer{padding:32px 0 48px;color:var(--muted);font-size:12px;line-height:18px;border-top:1px solid var(--border)}
footer details{margin:12px 0}
footer summary{cursor:pointer;color:var(--text-2);font:600 13px/18px var(--f-display);letter-spacing:.08em;text-transform:uppercase}
footer dl{display:grid;grid-template-columns:180px 1fr;gap:6px 16px;margin:12px 0 0}
footer dt{color:var(--text-2);font-weight:600}footer dd{margin:0}
@media (max-width:1000px){.tiles{grid-template-columns:repeat(3,1fr)}.tiles.four{grid-template-columns:repeat(2,1fr)}
 .two,.charts{grid-template-columns:minmax(0,1fr)}.mrow{grid-template-columns:140px minmax(130px,1fr) minmax(100px,1fr) 100px 56px 56px 56px 48px}}
@media (max-width:720px){.wrap{padding:0 16px}.band{padding:32px 0}.tabbar{margin:0 -16px 20px;padding:0 16px}
 .tiles,.tiles.small,.tiles.four,.heroes,.speed{grid-template-columns:repeat(2,minmax(0,1fr))}.heroes,.speed{grid-template-columns:minmax(0,1fr)}.squad-card .chips{justify-content:flex-start!important}.hide-m{display:none}
 .title{font-size:32px;line-height:36px}.squad-card{grid-template-columns:1fr}.meta{text-align:left}
 .ph-top{grid-template-columns:56px 1fr;padding:20px 16px 16px 20px;gap:14px}.avatar{width:56px;height:56px;font-size:24px}.window{grid-column:1/-1}
 .pn{font-size:26px;line-height:30px}.ph-strip{grid-template-columns:repeat(2,1fr)}.ph-strip>div{padding:10px 16px 10px 20px}
 .ph-strip>div:nth-child(3){border-left:0}.ph-strip>div:nth-child(n+3){border-top:1px solid var(--border)}
 .acc{grid-template-columns:minmax(0,1fr)}.acc svg{margin:0 auto}
 .mrow,.mh.squad .mrow{grid-template-columns:auto 1fr auto;grid-template-areas:"res map place" "kda kda kda";row-gap:6px;padding:10px 12px 10px 10px}
 .mrow .res{grid-area:res}.mrow .map{grid-area:map}.mrow .place{grid-area:place}
 .mrow .agent,.mrow .hdonly{display:none}
 .mrow .kda{grid-area:kda;display:flex;gap:6px 14px;flex-wrap:wrap;align-items:baseline}.mrow .kda span{display:inline}
 .mrow .n{display:none}.mrow.hd{display:none}.mrow .kda .mob{display:inline}
 th.hide-m,td.hide-m{display:none}.msub{display:block}
 th{white-space:normal;padding:8px}td{padding:8px}td:first-child{white-space:normal}.rho{gap:6px}.rho .ubar{width:44px;min-width:44px}
 .tv{font-size:30px}.sh h2{font-size:22px;line-height:28px}footer dl{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
""" % {"display": T.FONT_DISPLAY, "body": T.FONT_BODY, "mono": T.FONT_MONO}

JS = """(function(){var d=document;[].forEach.call(d.querySelectorAll('.tbl-scroll'),function(s){var w=s.firstElementChild,h=s.previousElementSibling;
function u(){var o=w.scrollWidth>w.clientWidth+2;s.classList.toggle('ovf',o);s.classList.toggle('end',w.scrollLeft+w.clientWidth>=w.scrollWidth-2);if(h&&h.classList.contains('scroll-hint'))h.classList.toggle('ovf',o);}
w.addEventListener('scroll',u,{passive:true});window.addEventListener('resize',u);u();});})();
(function(){var d=document,tabs=[].slice.call(d.querySelectorAll('[role=tab]'));if(!tabs.length)return;
function act(id,focus,push){tabs.forEach(function(t){var on=t.getAttribute('aria-controls')===id;t.setAttribute('aria-selected',on?'true':'false');t.tabIndex=on?0:-1;if(on&&focus)t.focus();});
[].forEach.call(d.querySelectorAll('.ppanel'),function(p){p.classList.toggle('active',p.id===id);});
if(push&&history.replaceState)history.replaceState(null,'','#'+id);}
tabs.forEach(function(t,i){t.addEventListener('click',function(ev){ev.preventDefault();act(t.getAttribute('aria-controls'),false,true);});
t.addEventListener('keydown',function(ev){var k=ev.key==='ArrowRight'?1:ev.key==='ArrowLeft'?-1:0;if(!k)return;ev.preventDefault();
var n=tabs[(i+k+tabs.length)%tabs.length];act(n.getAttribute('aria-controls'),true,true);});});
[].forEach.call(d.querySelectorAll('[data-goto]'),function(a){a.addEventListener('click',function(ev){ev.preventDefault();
act(a.getAttribute('data-goto'),false,true);d.getElementById('players').scrollIntoView({behavior:'smooth'});});});
var h=location.hash.slice(1),el=h&&d.getElementById(h);act(el&&el.classList.contains('ppanel')?h:tabs[0].getAttribute('aria-controls'),false,false);})();"""


# ---------------------------------------------------------------- formatting helpers
def _nan(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (not isinstance(v, str) and pd.isna(v))


def pct(v, d=1) -> str:
    return "—" if _nan(v) else f"{v * 100:.{d}f}"


def _slug(name: str, used: set) -> str:
    s = "p-" + (re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-") or "player")
    base, i = s, 2
    while s in used:
        s, i = f"{base}-{i}", i + 1
    used.add(s)
    return s


def _initials(name: str) -> str:
    parts = [p for p in re.split(r"[\s_\-.]+", str(name)) if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return str(name)[:2].upper() or "?"


def _wilson(k, n, z=1.96):
    if not n:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def tier_cls(p) -> str:
    name, _ = T.tier(float("nan") if _nan(p) else float(p))
    return TIER_CLS.get(name, "below")


def badge(p, lower_better=False) -> str:
    if _nan(p):
        return ""
    tip = f"{p:.0f}th percentile" + (" (lower raw value is better; already flipped)" if lower_better else "")
    return f'<span class="badge t-{tier_cls(p)}" title="{e(tip)}">{e(T.badge_text(float(p)))}</span>'


def tdot(p) -> str:
    if _nan(p):
        return ""
    _, col = T.tier(float(p))
    return f'<span class="dot" style="background:{col}" title="{e(T.badge_text(float(p)))}"></span>'


def meter(label, p, lower_better=False) -> str:
    if _nan(p):
        return (f'<div class="meter"><div class="lab"><span>{e(label)}</span><span>no percentile</span></div>'
                f'<div class="track"></div></div>')
    _, col = T.tier(float(p))
    note = " · lower is better" if lower_better else ""
    return (f'<div class="meter"><div class="lab"><span>{e(label)}</span><span>{p:.0f}th pct · {e(T.badge_text(float(p)))}</span></div>'
            f'<div class="track" role="meter" aria-valuenow="{p:.0f}" aria-valuemin="0" aria-valuemax="100" '
            f'aria-label="{e(label)} percentile {p:.0f}{note}"><div class="fill" style="width:{max(2, min(100, p)):.1f}%;background:{col}"></div></div></div>')


def tile(label, value, unit="", p=None, sub="", proxy=False, tip="", lower_better=False, no_pct_note=False) -> str:
    lab = f'<abbr title="{e(tip)}">{e(label)}</abbr>' if tip else e(label)
    if proxy:
        lab += ' <span class="pchip">PROXY</span>'
    u = f"<small>{e(unit)}</small>" if unit else ""
    b = badge(p, lower_better)
    if not b and no_pct_note:
        sub = (sub + " · " if sub else "") + "no percentile (n too small)"
    s = f'<div class="ts">{b}<span>{e(sub)}</span></div>' if (b or sub) else ""
    return f'<div class="tile"><div class="tl">{lab}</div><div class="tv">{e(value)}{u}</div>{s}</div>'


def mono(text, square=False) -> str:
    col = T.hue_for(text)
    letters = re.sub(r"[^A-Za-z0-9]", "", str(text))[:2].upper() or "?"
    return (f'<span class="mono-c{" mono-sq" if square else ""}" style="background:{T.rgba(col, .3)}" '
            f'aria-hidden="true">{e(letters)}</span>')


def agent_chip(agent) -> str:
    if _nan(agent):
        return ""
    return f'<span class="chip">{mono(agent)}{e(str(agent))}</span>'


def role_chip(role) -> str:
    return f'<span class="chip plain"><span class="glyph" aria-hidden="true">{T.ROLE_GLYPH.get(role, "◇")}</span>{e(str(role))}</span>'


def map_chip(m) -> str:
    return f'<span class="chip">{mono(m, True)}{e(str(m))}</span>'


def section(title, inner, lede="", meta="", sid="", alt=False) -> str:
    m = f'<span class="shm">{e(meta)}</span>' if meta else ""
    lp = f'<p class="lede">{e(lede)}</p>' if lede else ""
    idattr = f' id="{sid}"' if sid else ""
    return (f'<section class="band{" alt" if alt else ""}"{idattr}><div class="wrap"><div class="sh"><h2>{e(title)}</h2>{m}</div>'
            f'{lp}<hr class="rule">{inner}</div></section>')


# ---------------------------------------------------------------- charts
class _Charts:
    def __init__(self, inline_js: bool):
        self.first = True
        self.inline = inline_js

    def __call__(self, fig, title, caption="", aria="", wide=False, legend=True) -> str:
        if not legend:
            fig.update_layout(showlegend=False)
        legend = F._has_legend(fig)
        subplot_titles = any(getattr(a, "yref", "") == "paper" and (a.y or 0) >= 1 for a in fig.layout.annotations or [])
        fig.update_layout(title=None, margin=dict(t=12 + (34 if legend else 0) + (26 if subplot_titles else 0)))
        h = int(fig.layout.height or 360)
        js = (True if self.inline else "cdn") if self.first else False
        self.first = False
        body = fig.to_html(full_html=False, include_plotlyjs=js, config=T.PLOTLY_CONFIG,
                           default_width="100%", default_height=f"{h}px")
        cap = f'<p class="pcap">{e(caption)}</p>' if caption else ""
        return (f'<figure class="panel{" wide" if wide else ""}" style="margin:0" aria-label="{e(aria or title)}">'
                f'<h3>{e(title)}</h3>{cap}<div class="chart" style="min-height:{h}px">'
                f'<div class="fallback"><span>Chart unavailable offline: it needs the Plotly script (blocked CDN or no network). '
                f'Re-run with <code>--inline-js</code> for a self-contained file.</span></div>{body}</div></figure>')


# ---------------------------------------------------------------- sections
def _kpis(res: Results) -> str:
    team = res.team.set_index("metric")

    def t(m, label, unit_word="rounds"):
        if m not in team.index:
            return ""
        r = team.loc[m]
        return tile(label, pct(r.value), "%", sub=f"{int(r.wins)} of {int(r.rounds)} {unit_word}", tip=str(r.note))

    main = [t("Round win %", "Round win"), t("Attack win %", "Attack win"), t("Defense win %", "Defense win"),
            t("5v4 conversion", "5v4 conversion"), t("4v5 conversion", "4v5 conversion"), t("Clutch (1vX) win %", "Clutch win")]
    small = [t("Post-plant win %", "Post-plant win"), t("Retake win %", "Retake win"),
             t("Traded-death %", "Traded deaths", "deaths"), t("Isolated-death %", "Isolated deaths", "deaths")]
    notes = "".join(f"<li><b>{e(m)}</b>: {e(str(team.loc[m].note))}</li>" for m in team.index)
    return (f'<div class="tiles">{"".join(main)}</div><div class="tiles small">{"".join(small)}</div>'
            f'<details class="more" style="margin-top:8px"><summary>What each rate counts</summary>'
            f'<ul class="cap" style="margin:0 0 0 12px">{notes}</ul></details>')


def _roster(res: Results, slugs: dict, cm: dict) -> str:
    sq = res.squad_players
    cols = [("rounds", "Rounds", lambda v: f"{int(v)}", True), ("kd", "K/D", lambda v: f"{v:.2f}", True),
            ("kda", "K / D / A", None, None), ("adr", "ADR", lambda v: f"{v:.1f}", True),
            ("hs_pct_shrunk", "HS% (shrunk)", pct, True), ("kast", "KAST", pct, True), ("esr", "Opening win %", pct, True),
            ("traded_death_pct", "Traded %", pct, True), ("isolated_death_pct", "Isolated %", pct, False)]
    best = {c: (sq[c].max() if hi else sq[c].min()) for c, _, f, hi in cols if f is not None}
    head = '<th>Player</th><th>Agent</th><th class="hide-m">Role</th>' + "".join(
        f'<th class="n{" hide-m" if c in ("kda", "rounds") else ""}">{e(lbl)}</th>' for c, lbl, _, _ in cols)
    body = ""
    for _, r in sq.iterrows():
        cells = ""
        for c, _, f, _ in cols:
            if f is None:
                cells += f'<td class="n hide-m">{int(r.kills)} / {int(r.deaths)} / {int(r.assists)}</td>'
            else:
                cls = ("n best" if not _nan(r[c]) and r[c] == best[c] else "n") + (" hide-m" if c == "rounds" else "")
                cells += f'<td class="{cls}">{e(f(r[c]))}</td>'
        sid = slugs[r.puuid]
        body += (f'<tr><td><a class="pname" href="#{sid}" data-goto="{sid}"><span class="dot" style="background:{cm[r["name"]]}"></span>'
                 f'{e(str(r["name"]))}</a></td><td>{agent_chip(r.agent)}</td><td class="hide-m">{role_chip(r.role)}</td>{cells}</tr>')
    return (f'<p class="scroll-hint" aria-hidden="true">Swipe for more columns</p><div class="tbl-scroll"><div class="tbl-wrap"><table><caption class="sr">Squad roster with per-player totals</caption>'
            f'<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></div>'
            f'<p class="cap">Best value in each column in bold. Isolated % is better when lower. Click a name to open the profile.</p>')


def _silhouette(r, col) -> str:
    hits = int(r.hits) if not _nan(r.hits) else 0
    parts = [("HEAD", r.headshots, r.hs_pct), ("BODY", r.bodyshots, r.bs_pct), ("LEGS", r.legshots, r.ls_pct)]
    shares = [0 if _nan(s) else float(s) for _, _, s in parts]
    mx = max(shares) or 1
    op = [0.15 + 0.75 * s / mx for s in shares]
    top = shares.index(max(shares))
    stroke = [f' stroke="{C["text"]}" stroke-width="1.5"' if i == top else "" for i in range(3)]
    ys = [30, 98, 198]
    labels = ""
    rows = ""
    for i, (lbl, k, s) in enumerate(parts):
        k = 0 if _nan(k) else int(k)
        lo, hi = _wilson(k, hits)
        y = ys[i]
        labels += (f'<text x="150" y="{y}" font-family=\'{T.FONT_DISPLAY}\' font-weight="600" font-size="20" fill="{C["text"]}">'
                   f'{lbl} {pct(s)}%</text><text x="150" y="{y + 17}" font-size="11" fill="{C["muted"]}">'
                   f'CI {pct(lo)}–{pct(hi)} · {k} hits</text>')
        rows += f"<tr><td>{lbl.title()}</td><td>{pct(s)}%</td><td>{pct(lo)}–{pct(hi)}%</td><td>{k}</td></tr>"
    lines = "".join(f'<line x1="{x}" y1="{y - 6}" x2="142" y2="{y - 6}" stroke="{C["border_strong"]}" stroke-width="1" stroke-dasharray="2 2"/>'
                    for x, y in [(84, ys[0]), (98, ys[1]), (84, ys[2])])
    svg = (f'<svg viewBox="0 0 300 260" role="img" aria-labelledby="t-{id(r)} d-{id(r)}" xmlns="http://www.w3.org/2000/svg">'
           f'<title id="t-{id(r)}">Hit placement for {e(str(r["name"]))}</title>'
           f'<desc id="d-{id(r)}">Head {pct(parts[0][2])}%, body {pct(parts[1][2])}%, legs {pct(parts[2][2])}% of {hits} hits. '
           f'Hit placement, not hits per shot.</desc>'
           f'<g fill="{col}">'
           f'<circle cx="60" cy="28" r="20" fill-opacity="{op[0]:.2f}"{stroke[0]}/>'
           f'<rect x="54" y="47" width="12" height="9" rx="3" fill="{C["surface2"]}"/>'
           f'<g fill-opacity="{op[1]:.2f}"{stroke[1]}>'
           f'<path d="M34 56 Q60 49 86 56 Q94 58 92 70 L84 140 Q60 145 36 140 L28 70 Q26 58 34 56 Z"/>'
           f'<rect x="9" y="62" width="14" height="80" rx="7" transform="rotate(8 16 62)"/>'
           f'<rect x="97" y="62" width="14" height="80" rx="7" transform="rotate(-8 104 62)"/></g>'
           f'<g fill-opacity="{op[2]:.2f}"{stroke[2]}>'
           f'<rect x="37" y="146" width="21" height="104" rx="9"/><rect x="62" y="146" width="21" height="104" rx="9"/></g>'
           f'</g>{lines}{labels}</svg>')
    table = (f'<table class="sr"><caption>Hit placement</caption><thead><tr><th>Region</th><th>Share</th><th>95% CI</th>'
             f'<th>Hits</th></tr></thead><tbody>{rows}</tbody></table>')
    return svg + table


def _weapons(res: Results, puuid, col) -> str:
    k = res.kills
    kills = k[k.killer == puuid].groupby("weapon").size().rename("kills")
    w = res.weapons[res.weapons.puuid == puuid].set_index("weapon")[["hits", "hs_pct", "hs_lo", "hs_hi"]]
    d = w.join(kills, how="outer").fillna({"kills": 0, "hits": 0}).sort_values(["kills", "hits"], ascending=False)
    if d.empty:
        return '<p class="cap">No weapon data.</p>'
    tot = max(d.kills.sum(), 1)
    best_k, best_hs = d.kills.max(), d.hs_pct.max()

    def row(name, r):
        hs = "—" if _nan(r.hs_pct) else f"{pct(r.hs_pct)}%"
        ci = "" if _nan(r.hs_lo) else f'<span class="ci">{pct(r.hs_lo, 0)}–{pct(r.hs_hi, 0)}</span>'
        share = r.kills / tot
        return (f'<tr><td style="color:var(--text)">{e(str(name))}<div class="ubar"><i style="width:{share * 100:.1f}%;background:{col}"></i></div></td>'
                f'<td class="n{" best" if r.kills == best_k else ""}">{int(r.kills)}</td><td class="n hide-m">{int(r.hits)}</td>'
                f'<td class="n{" best" if not _nan(r.hs_pct) and r.hs_pct == best_hs else ""}">{hs}{ci}</td>'
                f'<td class="n">{share:.0%}</td></tr>')

    head = '<thead><tr><th>Weapon</th><th class="n">Kills</th><th class="n hide-m">Hits</th><th class="n">HS% · 95% CI</th><th class="n">Kill share</th></tr></thead>'
    rows = [row(n, r) for n, r in d.iterrows()]
    out = f'<p class="scroll-hint" aria-hidden="true">Swipe for more columns</p><div class="tbl-scroll"><div class="tbl-wrap"><table>{head}<tbody>{"".join(rows[:5])}</tbody></table>'
    if len(rows) > 5:
        out += (f'<details class="more"><summary>Show all {len(rows)} weapons</summary><table>{head}'
                f'<tbody>{"".join(rows[5:])}</tbody></table></details>')
    return out + '</div></div><p class="cap">HS% per weapon is an approximation: damage rows don\'t name the weapon, so hits are matched to the weapon bought that round.</p>'


def _result(f, o) -> str:
    return "w" if f > o else "l" if f < o else "d"


def _mrow(r, mid_cells, place="") -> str:
    res_ = _result(r.focus_rounds, r.opp_rounds)
    word = {"w": "Win", "l": "Loss", "d": "Draw"}[res_]
    dt = r.started_at
    return (f'<div class="mrow {res_}" role="row" aria-label="{word}, {int(r.focus_rounds)} to {int(r.opp_rounds)}, {e(str(r["map"]))}">'
            f'<div class="res"><span class="wl {res_}" aria-hidden="true">{res_.upper()}</span>'
            f'<span class="score">{int(r.focus_rounds)}<span class="opp"> – {int(r.opp_rounds)}</span></span></div>'
            f'<div class="map"><span class="mapmono" style="background:{T.rgba(T.hue_for(r["map"]), .22)};color:{T.hue_for(r["map"])}">'
            f'{e(str(r["map"])[:2].upper())}</span><div><b>{e(str(r["map"]))}</b><span>{dt:%b %d, %Y}</span></div></div>'
            f'{mid_cells}{place}</div>')


def _history_player(res: Results, puuid) -> str:
    tr = res.trend.copy()
    tr["place"] = tr.groupby("match_id").adr.rank(ascending=False, method="first")
    mine = tr[tr.puuid == puuid].sort_values("started_at", ascending=False)
    if mine.empty:
        return '<p class="cap">No matches.</p>'
    hd = ('<div class="mrow hd"><div>Result</div><div>Map</div><div class="hdonly">Agent</div><div>K / D / A</div>'
          '<div class="n">HS%</div><div class="n">ADR</div><div class="n">KAST</div><div class="n" title="ADR rank within the squad">Squad ADR #</div></div>')
    rows = []
    for _, r in mine.iterrows():
        kd = r.kills / max(r.deaths, 1)
        mid = (f'<div class="agent">{agent_chip(r.agent)}</div>'
               f'<div class="kda">{int(r.kills)} / {int(r.deaths)} / {int(r.assists)}<span class="{"" if kd >= 1 else "lo"}">{kd:.2f} K/D</span>'
               f'<span class="mob">ADR {r.adr:.0f}</span><span class="mob">HS {pct(r.hs_pct, 0)}%</span></div>'
               f'<div class="n">{pct(r.hs_pct)}%</div><div class="n">{r.adr:.0f}</div><div class="n">{pct(r.kast, 0)}%</div>')
        p = int(r.place)
        place = ('<span class="place mvp" title="Highest ADR in the squad this match">Top ADR</span>' if p == 1 else
                 f'<span class="place" title="ADR rank within the squad">{p}{ {2: "nd", 3: "rd"}.get(p, "th") }</span>')
        rows.append(_mrow(r, mid, place))
    out = f'<div class="mh" role="table" aria-label="Match history">{hd}{"".join(rows[:10])}'
    if len(rows) > 10:
        out += f'<details class="more"><summary>Show all {len(rows)} matches</summary>{"".join(rows[10:])}</details>'
    return out + '</div><p class="cap">Place = ADR rank within the squad for that match.</p>'


def _history_squad(res: Results, cm) -> str:
    tr = res.trend
    if tr.empty:
        return '<p class="cap">No matches.</p>'
    g = tr.sort_values("adr", ascending=False).groupby("match_id")
    m = g.agg(started_at=("started_at", "first"), map=("map", "first"), focus_rounds=("focus_rounds", "first"),
              opp_rounds=("opp_rounds", "first"), kills=("kills", "sum"), deaths=("deaths", "sum"),
              assists=("assists", "sum"), adr=("adr", "mean"), best=("name", "first"), best_adr=("adr", "first"))
    m = m.sort_values("started_at", ascending=False)
    hd = ('<div class="mrow hd"><div>Result</div><div>Map</div><div class="hdonly">Top ADR</div><div>Squad K / D / A</div>'
          '<div class="n">Avg ADR</div><div class="n">K/D</div></div>')
    rows = []
    for _, r in m.iterrows():
        kd = r.kills / max(r.deaths, 1)
        mid = (f'<div class="agent"><span class="chip plain"><span class="dot" style="background:{cm.get(r.best, T.OTHERS)}"></span>'
               f'{e(str(r.best))} · {r.best_adr:.0f}</span></div>'
               f'<div class="kda">{int(r.kills)} / {int(r.deaths)} / {int(r.assists)}<span class="mob">avg ADR {r.adr:.0f}</span>'
               f'<span class="mob">K/D {kd:.2f}</span><span class="mob">top: {e(str(r.best))}</span></div>'
               f'<div class="n">{r.adr:.0f}</div><div class="n">{kd:.2f}</div>')
        rows.append(_mrow(r, mid))
    wins = int((m.focus_rounds > m.opp_rounds).sum())
    out = f'<div class="mh squad" role="table" aria-label="Squad match history">{hd}{"".join(rows[:10])}'
    if len(rows) > 10:
        out += f'<details class="more"><summary>Show all {len(rows)} matches</summary>{"".join(rows[10:])}</details>'
    return out + f'</div><p class="cap">{wins} wins in {len(m)} matches. Squad totals cover the tracked squad members only.</p>'


def _player_panel(res: Results, r, sid, col, n_matches_of) -> str:
    ini = _initials(r["name"])
    tag = f'<span class="tag">#{e(str(r.tag))}</span>' if not _nan(r.tag) else ""
    style = f"--pc:{col};--pc-soft:{T.rgba(col, .18)};--pc-line:{T.rgba(col, .4)}"
    strip = "".join(
        f'<div><div class="k">{e(k)} {tdot(p) if p is not None else NOPCT}</div>'
        f'<div class="v">{e(v)}</div></div>'
        for k, v, p in [("K/D", f"{r.kd:.2f}", None), ("ADR", f"{r.adr:.1f}", r.pct_adr),
                        ("KAST", f"{pct(r.kast)}%", r.pct_kast), ("HS% (shrunk)", f"{pct(r.hs_pct_shrunk)}%", r.pct_hs_pct_shrunk)])
    header = (f'<div class="ph" style="{style}"><div class="ph-top"><div class="avatar" aria-hidden="true">{e(ini)}</div>'
              f'<div><h3 class="pn">{e(str(r["name"]))}{tag}</h3><div class="chips">{agent_chip(r.agent)}{role_chip(r.role)}'
              f'<span class="chip plain">{int(r.rounds)} rounds</span><span class="chip plain">{n_matches_of} matches</span></div></div>'
              f'<div class="window chips" aria-label="Data window"><span class="chip plain">All matches</span>'
              f'<span class="chip plain">All maps</span></div></div><div class="ph-strip">{strip}</div></div>')

    heroes = ""
    for key, lbl, what, proxy in [("score_aim", "Aim", "HS% (shrunk) and ADR percentiles", False),
                                  ("score_speed", "Engagement speed", "Opening duels, duel conversion, refrag latency", True),
                                  ("score_coord", "Coordination", "KAST, traded deaths, isolated deaths, assists", False)]:
        v = r[key]
        pc = "" if not proxy else ' <span class="pchip">PROXY</span>'
        heroes += (f'<div class="hero"><div class="tl">{e(lbl)}{pc}</div><div class="row">'
                   f'<div class="hv tc-{tier_cls(v)}">{"—" if _nan(v) else f"{v:.0f}"}<small>/100</small></div>{badge(v)}</div>'
                   f'{meter("Composite percentile", v)}<div class="what">{e(what)}</div></div>')

    fk, fd = int(r.fk), int(r.fd)
    tiles = [
        tile("K/D", f"{r.kd:.2f}", sub=f"{int(r.kills)} K · {int(r.deaths)} D · no percentile"),
        tile("ADR", f"{r.adr:.1f}", p=r.pct_adr, sub=f"{int(r.damage):,} dmg", no_pct_note=True),
        tile("KAST", pct(r.kast), "%", p=r.pct_kast, no_pct_note=True, tip="Kill, Assist, Survive or Traded"),
        tile("HS% (shrunk)", pct(r.hs_pct_shrunk), "%", p=r.pct_hs_pct_shrunk, no_pct_note=True,
             sub=f"raw {pct(r.hs_pct)}% · CI {pct(r.hs_lo)}–{pct(r.hs_hi)}", tip="Hit placement, not hits per shot"),
        tile("Opening duel win", pct(r.esr), "%", p=r.pct_esr, sub=f"FK {fk} · FD {fd}", no_pct_note=True),
        tile("Duel conversion", pct(r.duel_win_pct), "%", p=r.pct_duel_win_pct, sub=f"{int(r.duels)} duels", no_pct_note=True),
        tile("Traded deaths", pct(r.traded_death_pct), "%", p=r.pct_traded_death_pct, no_pct_note=True,
             sub=f"{int(r.traded_deaths)} of {int(r.deaths)} deaths"),
        tile("Isolated deaths", pct(r.isolated_death_pct), "%", p=r.pct_isolated_death_pct, lower_better=True,
             no_pct_note=True, sub="lower is better"),
        tile("Assists / round", f"{r.assists_pr:.2f}", p=r.pct_assists_pr, sub=f"{int(r.assists)} assists", no_pct_note=True),
        tile("Trade kills / round", f"{r.trade_kills_pr:.2f}", sub=f"{int(r.trade_kills)} trade kills"),
        tile("Round win", pct(r.win_pct), "%", sub=f"{int(r.rounds_won)} of {int(r.rounds)} rounds"),
        tile("Refrag latency", "—" if _nan(r.refrag_ms_median) else f"{r.refrag_ms_median / 1000:.2f}", "s median",
             p=r.pct_refrag_ms_median, proxy=True, lower_better=True, no_pct_note=True,
             tip="Proxy: mixes reaction time with positioning. Lower is better."),
    ]
    acc = (f'<div class="card"><h3>Accuracy — hit placement, not hits per shot</h3>'
           f'<div class="shrunk">Shrunk HS% <b style="color:var(--text)">{pct(r.hs_pct_shrunk)}</b> {badge(r.pct_hs_pct_shrunk)}</div>'
           f'<div class="acc">{_silhouette(r, col)}<p class="note">Share of {int(r.hits):,} hits landing on each region. '
           f'No VALORANT API reports shots fired, so this is not accuracy per shot. Shrinkage pulls small samples toward '
           f'the population average so a lucky few hits can\'t top the ranking. Intervals are 95% Wilson CIs.</p></div></div>')
    weap = f'<div class="card"><h3>Weapons</h3>{_weapons(res, r.puuid, col)}</div>'
    speed = (f'<div class="card" style="margin-top:12px"><h3>Engagement speed (proxy, not reaction time)</h3>'
             f'<div class="proxy"><span class="pchip">PROXY</span><span>Match data has no reaction-time field and damage events '
             f'have no timestamps. Peeker\'s advantage (≈71–141 ms) is larger than the 20–50 ms gaps that decide duels, so these '
             f'show who wins fights and how fast trades come, not how fast anyone reacts.</span></div>'
             f'<div class="speed">{meter("Opening duel win %", r.pct_esr)}{meter("Duel conversion", r.pct_duel_win_pct)}'
             f'{meter("Refrag latency (lower is better)", r.pct_refrag_ms_median, True)}</div>'
             f'<p class="cap">Median refrag {"—" if _nan(r.refrag_ms_median) else f"{r.refrag_ms_median:.0f} ms"} over '
             f'{int(r.trade_kills)} trade kills · median first engagement {"—" if _nan(r.opening_time_median_s) else f"{r.opening_time_median_s:.1f} s"} '
             f'into the round · {int(r.opening_attempts)} opening duels.</p></div>')
    return (f'<article class="ppanel" id="{sid}" role="tabpanel" aria-label="{e(str(r["name"]))}">{header}'
            f'<div class="heroes">{heroes}</div><p class="cap">Equal-weight composites are a design choice, not a standard.</p>'
            f'<h3 class="sub-h">Stats</h3><div class="tiles four">{"".join(tiles)}</div>'
            f'<div class="two" style="margin-top:12px">{acc}{weap}</div>{speed}'
            f'<h3 class="sub-h">Match history</h3>{_history_player(res, r.puuid)}</article>')


def _validation(res: Results) -> str:
    v = res.validation
    rows = ""
    for _, r in v.iterrows():
        a = float(r.aligned_rho)
        vc = str(r.verdict)
        col = T.VERDICT.get(vc, T.C["draw"])
        rows += (f'<tr><td style="color:var(--text)">{e(str(r.metric))}<span class="msub">{e(str(r.trait))}</span></td>'
                 f'<td class="hide-m">{e(str(r.trait))}</td>'
                 f'<td class="n"><span class="rho"><span class="ubar"><i style="width:{max(0, a) * 100:.0f}%;background:{col}"></i></span>'
                 f'{a:+.2f}</span></td><td class="n hide-m">{float(r.rho):+.2f}</td>'
                 f'<td><span class="verdict v-{e(vc)}">{e(vc)}</span></td></tr>')
    return (f'<div class="chips" style="margin-bottom:12px"><span class="chip plain" style="color:var(--notice-border);border-color:rgba(242,193,78,.5)">'
            f'Synthetic validation</span></div><p class="scroll-hint" aria-hidden="true">Swipe for more columns</p><div class="tbl-scroll"><div class="tbl-wrap"><table><thead><tr><th>Metric</th><th class="hide-m">Planted trait</th>'
            f'<th class="n">Agreement (<span style="text-transform:none">ρ</span>, signed)</th><th class="n hide-m">Raw <span style="text-transform:none">ρ</span></th><th>Verdict</th></tr></thead><tbody>{rows}</tbody></table></div></div>'
            f'<p class="cap">Verdict: strong ≥ 0.6, moderate ≥ 0.3, weak below. Tests the metrics against the simulator\'s assumptions, not real players.</p>')


def render(res: Results, out="report.html", title="VALORANT squad performance", inline_js: bool = False) -> Path:
    synthetic = res.focus.get("source") == "synthetic"
    s = res.settings
    sq = res.squad_players
    cm = T.player_colors(sq["name"])
    used: set = set()
    slugs = {p: _slug(n, used) for p, n in zip(sq.puuid, sq.name)}
    matches = res.tables["matches"]
    n_rounds = int(matches.rounds_played.sum()) if "rounds_played" in matches else int(sq.rounds.max())
    d0, d1 = matches.started_at.min(), matches.started_at.max()
    now = datetime.now(timezone.utc)
    chart = _Charts(inline_js)
    parts = []

    if synthetic:
        parts.append('<div class="wrap"><div class="banner" role="note"><span class="ic" aria-hidden="true">⚠</span><div><b>Sample data</b> · '
                     'synthetic matches in HenrikDev v4 format with planted player traits. Run <code>valdash fetch</code> '
                     'with your own key to analyse real matches.</div></div></div>')
    sample = '<span class="sample">SAMPLE</span>' if synthetic else ""
    parts.append(f'<div class="wrap"><header class="topbar"><div class="brand">valdash {sample}</div>'
                 f'<div class="meta"><b>{s["n_matches"]} matches · {n_rounds} rounds · trade window {s["trade_window_ms"]} ms</b><br>'
                 f'generated {now:%Y-%m-%d %H:%M} UTC</div></header>')

    maps = matches["map"].value_counts()
    map_chips = "".join(f'<span class="chip">{mono(m, True)}{e(str(m))} <span class="muted">{c}</span></span>' for m, c in maps.items())
    squad_chips = "".join(f'<span class="chip plain"><span class="dot" style="background:{cm[n]}"></span>{e(str(n))}</span>' for n in sq.name)
    focus_name = res.players.loc[res.focus["puuid"], "name"] if res.focus.get("puuid") in res.players.index else sq.name.iloc[0]
    parts.append(f'<div class="card squad-card"><div><p class="kicker">Squad report · focus {e(str(focus_name))}</p>'
                 f'<h1 class="title">{e(title)}</h1><p class="sub">{s["n_matches"]} matches · {d0:%b %d, %Y} – {d1:%b %d, %Y} · '
                 f'{len(sq)} players · percentiles vs. {len(res.population)} players with ≥{s["min_rounds"]} rounds</p></div>'
                 f'<div class="chips" style="justify-content:flex-end">{squad_chips}</div>'
                 f'<div class="chips" style="grid-column:1/-1"><span class="tl" style="margin-right:6px">Map pool</span>{map_chips}</div></div></div>')

    parts.append(section("Team overview", _kpis(res), meta=f"n = {n_rounds} rounds",
                         lede="Situational win rates for the whole squad. Each tile shows the count behind the rate."))
    parts.append(section("Roster", _roster(res, slugs, cm), alt=True, meta=f"{len(sq)} players"))

    tabs = "".join(f'<a class="tab" role="tab" id="tab-{slugs[r.puuid]}" href="#{slugs[r.puuid]}" aria-controls="{slugs[r.puuid]}" '
                   f'aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}">'
                   f'<span class="dot" style="background:{cm[r["name"]]}"></span>{e(str(r["name"]))}<span class="ag">{e(str(r.agent))}</span></a>'
                   for i, (_, r) in enumerate(sq.iterrows()))
    nm = res.trend.groupby("puuid").match_id.nunique()
    panels = "".join(_player_panel(res, r, slugs[r.puuid], cm[r["name"]], int(nm.get(r.puuid, 0))) for _, r in sq.iterrows())
    parts.append(section("Player profiles", f'<nav class="tabbar" aria-label="Players"><div class="tablist" role="tablist">{tabs}</div></nav>{panels}',
                         sid="players", lede="Percentiles against every player in the sample with enough rounds. "
                         "Pick a player; the link updates so a profile can be shared."))

    acc = "".join([
        chart(F.profile_scores(res), "Composite scores", "Equal-weight composites; weights are a design choice, not a standard.", wide=True),
        chart(F.hit_split(res), "Hit placement", "Share of hits to head, body and legs. Hit placement, not hits per shot."),
        chart(F.hs_trend(res), "Headshot %, rolling 5 matches"),
        chart(F.weapon_hs(res), "HS% by weapon", "Approximation: damage rows don't name the weapon. Bars are 95% CIs."),
        chart(F.aim_scatter(res), "Aim against the field", f"Grey: other players with ≥{s['min_rounds']} rounds."),
    ])
    parts.append(section("Squad comparison: aim", f'<div class="charts">{acc}</div>', alt=True,
                         lede="No VALORANT API reports shots fired, so this is hit placement (share of hits to head, body and legs), not hits per shot."))
    spd = "".join([chart(F.duels(res), "Opening duels and duel conversion"),
                   chart(F.refrag_ecdf(res), "Refrag latency", "Proxy: mixes reaction with positioning. Curves further left trade faster.")])
    parts.append(section("Engagement speed (proxy, not reaction time)", f'<div class="charts">{spd}</div>',
                         lede="Match data has no reaction-time field and damage events have no timestamps. Peeker's advantage "
                              "(≈71–141 ms) is larger than the 20–50 ms gaps that decide duels, so these show who wins fights and how fast trades come."))
    coord = "".join([
        chart(F.situations(res), "Situational win rates", "Light ticks: published pro references."),
        chart(F.spacing(res), "Spacing vs. trades", f"Deaths traded within {s['trade_window_ms'] / 1000:.0f} s, by distance to the nearest living teammate."),
        chart(F.kast_roles(res), "KAST vs. role range", "Grey bands: pro KAST range for the role (esports.net)."),
        chart(F.assist_heatmap(res), "Who sets up whom", "Rows assist, columns get the kill."),
    ])
    parts.append(section("Team coordination", f'<div class="charts">{coord}</div>', alt=True,
                         lede=f"Trades use a {s['trade_window_ms']} ms window. Positions are only recorded at kills, plants and defuses."))

    last = matches.sort_values("started_at").iloc[-1]
    rr = _result(last.focus_rounds, last.opp_rounds)
    leg = "".join(f'<span><i class="lg" style="background:{cm[n]}"></i>{e(str(n))} kill</span>' for n in sq.name)
    leg += (f'<span><i class="lg hollow"></i>Squad death</span><span><i class="lg ring"></i>Trade</span>'
            f'<span><i class="lg bar" style="background:{C["draw"]}"></i>Plant</span>'
            f'<span><i class="lg sq" style="background:{C["win"]}"></i>Round won (W)</span>'
            f'<span><i class="lg sq" style="background:{C["loss"]}"></i>Round lost (L)</span>')
    mhead = (f'<div class="mhead"><span class="wl {rr}">{rr.upper()}</span><span class="score">{int(last.focus_rounds)}'
             f'<span class="opp"> – {int(last.opp_rounds)}</span></span>{map_chip(last["map"])}'
             f'<span class="chip plain">{last.started_at:%b %d, %Y}</span></div><div class="legend">{leg}</div>')
    tl = chart(F.round_timeline(res), "Round timeline", "Bigger dots are first bloods.", legend=False,
               aria=f"Round-by-round kills, deaths, trades and plants for {last["map"]}")
    parts.append(section("Latest match, round by round", mhead + tl,
                         lede="Filled dots are squad kills in the killer's colour, hollow dots squad deaths, large rings trades, grey bars plants."))
    parts.append(section("Squad match history", _history_squad(res, cm), alt=True, meta=f"{s['n_matches']} matches"))
    if res.validation is not None:
        parts.append(section("Do the proxies measure what they claim?", _validation(res),
                             lede="Spearman correlation of each metric with the trait planted in the simulator, signed so higher = agreement."))

    gl = "".join(f"<dt>{e(a)}</dt><dd>{e(b)}</dd>" for a, b in GLOSSARY)
    parts.append(f'<footer><div class="wrap"><p>{s["n_matches"]} matches · trade window {s["trade_window_ms"]} ms · population ≥{s["min_rounds"]} rounds · '
                 f'generated {now:%Y-%m-%d %H:%M} UTC by valdash.'
                 f'{" Built from synthetic sample data." if synthetic else ""}</p>'
                 f'<details><summary>Metric glossary</summary><dl>{gl}</dl></details>'
                 f'<p>Not affiliated with Riot Games. VALORANT is a trademark of Riot Games, Inc.</p></div></footer>')

    doc = (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>{e(title)}</title>{T.FONTS_LINK}<script>document.documentElement.classList.add('js')</script>"
           f"<style>{CSS}</style></head><body>{''.join(parts)}<script>{JS}</script></body></html>")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out
