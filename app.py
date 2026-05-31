"""
算数文章題テスト自動生成システム  v7.0  ─  Streamlit Webアプリ版
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  PDF生成 → window.print() によるブラウザ印刷ダイアログに変更
  5問ブレンドロジック: 選択単元数に関わらず必ず合計5問固定
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

【起動方法】
  streamlit run app.py

【必要ライブラリ】
  pip install streamlit jinja2 pandas
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import os
import re
import random
import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from jinja2 import Environment, BaseLoader


# ══════════════════════════════════════════════
#  CSV 自動検索
# ══════════════════════════════════════════════
def find_csv_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    prefix   = "小学生算数文章題5問自動生成テストサンプル"
    for fname in sorted(os.listdir(base_dir)):
        if fname.startswith(prefix) and fname.endswith(".csv"):
            return os.path.join(base_dir, fname)
    return None

CSV_PATH = find_csv_path()


# ══════════════════════════════════════════════
#  CSV 読み込み（キャッシュ）
# ══════════════════════════════════════════════
@st.cache_data
def load_data(path):
    for enc in ["shift_jis", "cp932", "utf-8-sig", "utf-8"]:
        try:
            df = pd.read_csv(path, encoding=enc)
            df = df.dropna(subset=["問題文"])
            df = df[df["問題文"].str.strip() != ""]
            return df.reset_index(drop=True)
        except Exception:
            continue
    raise ValueError(f"CSVを読み込めません: {path}")


# ══════════════════════════════════════════════
#  LaTeX → HTML 変換（大将のロジックをそのまま維持）
# ══════════════════════════════════════════════
def latex_to_html(text):
    def rep(m):
        inner = m.group(1).strip()
        p = re.match(r"^(\d+)\s*\\frac\{([^}]+)\}\{([^}]+)\}$", inner)
        if p:
            return (f'<span class="mixed-num">'
                    f'<span class="mixed-int">{p.group(1)}</span>'
                    f'<span class="frac">'
                    f'<span class="frac-num">{p.group(2)}</span>'
                    f'<span class="frac-den">{p.group(3)}</span>'
                    f"</span></span>")
        p2 = re.match(r"^\\frac\{([^}]+)\}\{([^}]+)\}$", inner)
        if p2:
            return (f'<span class="frac">'
                    f'<span class="frac-num">{p2.group(1)}</span>'
                    f'<span class="frac-den">{p2.group(2)}</span>'
                    f"</span>")
        return inner
    return re.sub(r"\$([^$]+)\$", rep, str(text))


# ══════════════════════════════════════════════
#  5問ブレンド抽出ロジック
#  選択カテゴリ数に関わらず必ず合計5問を返す
#  ─────────────────────────────────────────────
#  例）2カテゴリ選択 → [3問, 2問] をランダム割り当て
#  例）3カテゴリ選択 → [2問, 2問, 1問] をランダム割り当て
#  例）5カテゴリ選択 → 各1問
#  例）7カテゴリ選択 → ランダムに5つ選んで各1問
# ══════════════════════════════════════════════
def blend_questions(df, selected_cats, used_idx, total=5):
    """
    selected_cats の各カテゴリから均等にブレンドして
    合計 total 問を抽出して返す。
    """
    n_cats = len(selected_cats)

    if n_cats == 0:
        return []

    if n_cats >= total:
        # カテゴリ数が5以上 → ランダムに5種選んで各1問
        chosen_cats = random.sample(selected_cats, total)
        dist = [1] * total
    else:
        # カテゴリ数が5未満 → 均等に割り振り（あまりはランダムに加算）
        chosen_cats = selected_cats[:]
        base, rem   = divmod(total, n_cats)
        dist        = [base + 1] * rem + [base] * (n_cats - rem)
        random.shuffle(dist)

    questions = []
    for cat, n_pick in zip(chosen_cats, dist):
        pool = df[(df["小カテゴリ"] == cat) & (~df.index.isin(used_idx))]
        if len(pool) < n_pick:
            # 使い切ったらそのカテゴリの使用済みをリセット
            used_idx.difference_update(set(df[df["小カテゴリ"] == cat].index))
            pool = df[df["小カテゴリ"] == cat]
        sampled = pool.sample(n=min(n_pick, len(pool)))
        used_idx.update(sampled.index.tolist())
        for _, row in sampled.iterrows():
            questions.append({
                "text_html": latex_to_html(row["問題文"]),
                "cat":       cat,
            })

    random.shuffle(questions)
    return questions


# ══════════════════════════════════════════════
#  HTMLテンプレート（_TEMPLATE）
#  ★大将のCSS・HTML構造は1文字も変更しない★
#  印刷時にStreamlit UIを非表示にする
#  @media print CSS のみ外側に追加
# ══════════════════════════════════════════════
_TEMPLATE = """\
<!DOCTYPE html>
<html lang="ja"><head><meta charset="UTF-8"><style>
@page{size:A4;margin:0}
@font-face{font-family:'JPFont';src:url('{{ font_url }}');font-weight:normal;font-style:normal}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html,body{width:210mm;height:297mm;overflow:hidden}
body{font-family:'JPFont',sans-serif;font-size:12pt;color:#000;background:#fff;
     display:flex;flex-direction:column;padding:7mm 14mm 5mm}
.header{border-top:3px solid #000;border-bottom:1px solid #000;
        padding:3mm 5mm 2.5mm;flex-shrink:0}
.header-top{display:flex;align-items:baseline;
            justify-content:space-between;margin-bottom:2.5mm}
.test-title{font-size:20pt;font-weight:700;letter-spacing:0.02em;white-space:nowrap}
.score-info{font-size:9.5pt;white-space:nowrap;padding-left:4mm}
.header-bottom{display:flex;align-items:flex-end;gap:4mm}
.date-line{font-size:10pt;border-bottom:1.5px solid #000;
           padding:0 2mm 1mm;white-space:nowrap;display:inline-block}
.name-row{display:flex;align-items:flex-end;gap:3mm;flex:1}
.field-label{font-size:11pt;white-space:nowrap;padding-bottom:1mm}
.name-line{flex:1;border-bottom:1.5px solid #000;height:7mm;max-width:70mm}
.score-row{display:flex;align-items:flex-end;gap:2mm;flex-shrink:0}
.score-line{width:22mm;border-bottom:1.5px solid #000;height:7mm}
.score-unit{font-size:10pt;padding-bottom:1mm}
.questions{flex:1;display:flex;flex-direction:column;margin-top:2mm;min-height:0}
.q-block{flex:1 1 0;min-height:0;display:flex;flex-direction:column;padding:1.5mm 0 0}
.q-top{flex:1;display:flex;align-items:stretch;gap:3mm;min-height:0}
.q-num{width:8mm;height:8mm;flex-shrink:0;border:1.5px solid #000;background:#fff;
       display:flex;align-items:center;justify-content:center;
       font-size:12pt;font-weight:700}
.q-body{flex:1;display:flex;flex-direction:column;min-height:0}
.q-text{font-size:11.5pt;line-height:1.75;flex-shrink:0;margin-bottom:1mm}
.mixed-num{display:inline-block;vertical-align:middle;white-space:nowrap;margin:0 2px;line-height:1}
.mixed-int{display:inline-block;vertical-align:middle;font-size:11.5pt;line-height:1;margin-right:1px}
.frac{display:inline-block;vertical-align:middle;text-align:center;
      font-size:9pt;line-height:1.1;margin:0 1px}
.frac-num{display:block;border-bottom:1px solid #333;padding:0 3px 0.5px;
          min-width:12px;text-align:center;line-height:1.25}
.frac-den{display:block;padding:0.5px 3px 0;min-width:12px;
          text-align:center;line-height:1.25}
.q-work{flex:1;min-height:5mm}
.q-answer-row{display:flex;justify-content:flex-end;align-items:flex-end;
              flex-shrink:0;margin-bottom:1.5mm}
.ans-line{width:55mm;border-bottom:1.5px solid #000;display:flex;
          align-items:flex-end;padding-bottom:1mm}
.ans-label{font-size:10.5pt;padding-left:1mm;white-space:nowrap}
.footer{border-top:0.5px solid #aaa;padding:1.5mm 0;text-align:center;
        font-size:7pt;color:#999;flex-shrink:0}
</style></head><body>
<div class="header">
  <div class="header-top">
    <span class="test-title">第{{ round_num }}回　算数　{{ test_label }}</span>
    <span class="score-info">１問２０点　合計１００点満点</span>
  </div>
  <div class="header-bottom">
    <div><span class="date-line">　　月　　日</span></div>
    <div class="name-row">
      <span class="field-label">名　前</span>
      <div class="name-line"></div>
    </div>
    <div class="score-row">
      <span class="field-label" style="font-size:9.5pt;">点　数</span>
      <div class="score-line"></div>
      <span class="score-unit">点</span>
    </div>
  </div>
</div>
<div class="questions">
{% for q in questions %}
<div class="q-block">
  <div class="q-top">
    <div class="q-num">{{ loop.index }}</div>
    <div class="q-body">
      <p class="q-text">{{ q.text_html | safe }}</p>
      <div class="q-work"></div>
      <div class="q-answer-row">
        <div class="ans-line"><span class="ans-label">答え：</span></div>
      </div>
    </div>
  </div>
</div>
{% endfor %}
</div>
<div class="footer">算数文章題・自動生成システム　v7.0</div>
</body></html>"""

_env  = Environment(loader=BaseLoader(), autoescape=False)
_tmpl = _env.from_string(_TEMPLATE)


# ══════════════════════════════════════════════
#  テスト用紙 HTML を生成（1枚分）
# ══════════════════════════════════════════════
def render_sheet_html(questions, round_num, test_label):
    return _tmpl.render(
        questions  = questions,
        round_num  = round_num,
        test_label = test_label,
        font_url   = "",          # ブラウザ表示はOSフォントを使用
    )


# ══════════════════════════════════════════════
#  Streamlit UI
# ══════════════════════════════════════════════
def main():
    st.set_page_config(
        page_title = "算数テスト自動生成",
        page_icon  = "📝",
        layout     = "centered",
    )

    # ── Streamlit UI用CSS ＋ 印刷時にUI非表示 ──
    st.markdown("""
    <style>
      /* ── 画面表示用 ── */
      .block-container { max-width: 720px; padding: 1.5rem 1rem; }
      h1 { font-size: 1.5rem !important; }
      h3 { font-size: 1.1rem !important; margin-top: 1.2rem; }
      div.stButton > button {
        width: 100%; height: 3.2rem;
        font-size: 1.1rem; font-weight: bold; border-radius: 8px;
      }
      .stCheckbox label { font-size: 1rem; }
      hr { margin: 1rem 0; }

      /* ── 印刷ボタン ── */
      .print-btn {
        display: block;
        width: 100%;
        padding: 14px;
        margin: 8px 0 16px;
        background: #1a7f37;
        color: white !important;
        font-size: 1.1rem;
        font-weight: bold;
        text-align: center;
        border: none;
        border-radius: 8px;
        cursor: pointer;
        text-decoration: none;
      }
      .print-btn:hover { background: #166430; }

      /* ── 印刷時：Streamlit UIをすべて非表示 ── */
      @media print {
        header[data-testid="stHeader"],
        section[data-testid="stSidebar"],
        div[data-testid="stToolbar"],
        div[data-testid="stDecoration"],
        div[data-testid="stStatusWidget"],
        #MainMenu,
        footer,
        .stButton,
        .stMarkdown:not(.print-target),
        h1, h3,
        [data-testid="stCaptionContainer"],
        [data-testid="stVerticalBlock"] > div:not(.print-target) {
          display: none !important;
        }
        /* テスト用紙iframeだけを全画面で表示 */
        iframe {
          width: 210mm !important;
          height: 297mm !important;
          border: none !important;
          position: fixed !important;
          top: 0 !important;
          left: 0 !important;
        }
      }
    </style>
    """, unsafe_allow_html=True)

    st.title("📝 算数テスト自動生成システム")
    st.caption("小学生向け　文章題テストをワンタップで作成")

    # ── CSV 確認 ──
    if CSV_PATH is None or not os.path.exists(CSV_PATH or ""):
        st.error(
            "CSVファイルが見つかりません。\n\n"
            "`app.py` と同じフォルダに\n"
            "「小学生算数文章題5問自動生成テストサンプル*.csv」\n"
            "を置いてください。"
        )
        st.stop()
    st.caption(f"📂 データ: `{os.path.basename(CSV_PATH)}`")

    df      = load_data(CSV_PATH)
    all_dai = sorted(df["大カテゴリ"].unique().tolist())

    # ════════════════════════════
    #  STEP 1：学年（大カテゴリ）
    # ════════════════════════════
    st.markdown("### 📚 STEP 1　学年を選ぶ")
    selected_dai = []
    cols = st.columns(2)
    for i, dai in enumerate(all_dai):
        n = len(df[df["大カテゴリ"] == dai])
        if cols[i % 2].checkbox(f"{dai}（{n}問）", key=f"dai_{dai}"):
            selected_dai.append(dai)

    if selected_dai:
        df_target      = df[df["大カテゴリ"].isin(selected_dai)]
        available_cats = sorted(df_target["小カテゴリ"].unique().tolist())
    else:
        df_target      = df.iloc[0:0]
        available_cats = []

    # ════════════════════════════
    #  STEP 2：出題モード
    # ════════════════════════════
    st.markdown("### ⚙️ STEP 2　出題モードを選ぶ")
    mode = st.radio(
        "",
        ["🎲 ランダムまとめ（小カテゴリをランダムに5種選ぶ）",
         "📌 単元指定（出題する小カテゴリを自分で選ぶ）"],
        label_visibility="collapsed",
    )
    is_random = mode.startswith("🎲")

    selected_cats = []
    if not is_random:
        if available_cats:
            st.markdown("**出題する単元を選んでください**")
            st.caption("選んだ単元から均等にブレンドして合計5問を自動生成します")
            cat_cols = st.columns(2)
            for i, cat in enumerate(available_cats):
                n = len(df_target[df_target["小カテゴリ"] == cat])
                if cat_cols[i % 2].checkbox(
                        f"{cat}（{n}問）", key=f"cat_{cat}"):
                    selected_cats.append(cat)
        else:
            st.info("まず学年を選んでください。")

    # ════════════════════════════
    #  STEP 3：枚数・タイトル
    # ════════════════════════════
    st.markdown("### 📄 STEP 3　枚数とタイトル")
    col_n, col_t = st.columns([1, 2])
    with col_n:
        n_sheets = st.selectbox("枚数", [1, 2, 3, 4, 5, 6, 8, 10], index=3)
    with col_t:
        test_label = st.text_input("テストのタイトル",
                                   value="文章題テスト", max_chars=20)

    # ════════════════════════════
    #  生成ボタン
    # ════════════════════════════
    st.markdown("---")

    ready = True
    if not selected_dai:
        st.info("👆 学年を1つ以上選んでください。")
        ready = False
    elif not is_random and len(selected_cats) == 0:
        st.info("👆 出題する単元を選んでください。")
        ready = False

    if ready and st.button("✨ テストを作成する", type="primary"):
        used_idx    = set()
        sheets_html = []

        target_cats = available_cats if is_random else selected_cats

        for sheet in range(n_sheets):
            if is_random:
                # ランダムモード：全カテゴリから5種ランダム選択
                chosen = random.sample(
                    target_cats, min(5, len(target_cats)))
                questions = blend_questions(
                    df_target, chosen, used_idx, total=5)
            else:
                # 単元指定モード：選択単元を均等ブレンドして5問固定
                questions = blend_questions(
                    df_target, target_cats, used_idx, total=5)

            sheets_html.append(
                render_sheet_html(questions, sheet + 1, test_label))

        st.session_state["sheets_html"] = sheets_html
        st.session_state["n_sheets"]    = n_sheets
        st.session_state["test_label"]  = test_label

    # ════════════════════════════
    #  テスト用紙プレビュー ＋ 印刷ボタン
    # ════════════════════════════
    if "sheets_html" in st.session_state:
        sheets = st.session_state["sheets_html"]
        n      = st.session_state["n_sheets"]
        lb     = st.session_state["test_label"]

        st.success(f"✅ {n}枚のテストが完成しました！")

        # ── 印刷ボタン（window.print() を発火） ──
        # StreamlitのiframeからOuter windowのprint()を呼ぶため
        # ボタンはiframe内のHTMLに組み込む
        st.markdown("---")
        st.markdown("#### 🖨️ 印刷 / PDF保存")
        st.caption("ボタンを押すとブラウザの印刷ダイアログが開きます。"
                   "「送信先：PDFに保存」を選ぶとPDFとして保存できます。")

        # 全ページを1つのHTMLに結合
        # 各ページの間に印刷用改ページを挿入
        all_pages_html = ""
        for i, html in enumerate(sheets):
            # <body>...</body> の中身を抽出
            body_match = re.search(
                r"<body[^>]*>(.*?)</body>", html, re.DOTALL)
            body_content = body_match.group(1) if body_match else html

            page_break = (
                '<div style="page-break-before:always;"></div>\n'
                if i > 0 else ""
            )
            all_pages_html += page_break + body_content

        # 印刷ボタン付きの完全HTML
        print_html = f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="UTF-8">
<style>
/* ── テスト用紙スタイル（大将のCSSをそのまま埋め込み） ── */
@page{{size:A4;margin:0}}
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html{{background:#e8e8e8;}}
body{{font-family:'Yu Gothic','Meiryo','MS Gothic',sans-serif;font-size:12pt;
     color:#000;background:#fff;display:flex;flex-direction:column;
     padding:7mm 14mm 5mm;width:210mm;min-height:297mm;
     margin:0 auto;}}
.header{{border-top:3px solid #000;border-bottom:1px solid #000;
        padding:3mm 5mm 2.5mm;flex-shrink:0}}
.header-top{{display:flex;align-items:baseline;
            justify-content:space-between;margin-bottom:2.5mm}}
.test-title{{font-size:20pt;font-weight:700;letter-spacing:0.02em;white-space:nowrap}}
.score-info{{font-size:9.5pt;white-space:nowrap;padding-left:4mm}}
.header-bottom{{display:flex;align-items:flex-end;gap:4mm}}
.date-line{{font-size:10pt;border-bottom:1.5px solid #000;
           padding:0 2mm 1mm;white-space:nowrap;display:inline-block}}
.name-row{{display:flex;align-items:flex-end;gap:3mm;flex:1}}
.field-label{{font-size:11pt;white-space:nowrap;padding-bottom:1mm}}
.name-line{{flex:1;border-bottom:1.5px solid #000;height:7mm;max-width:70mm}}
.score-row{{display:flex;align-items:flex-end;gap:2mm;flex-shrink:0}}
.score-line{{width:22mm;border-bottom:1.5px solid #000;height:7mm}}
.score-unit{{font-size:10pt;padding-bottom:1mm}}
.questions{{flex:1;display:flex;flex-direction:column;margin-top:2mm;min-height:0}}
.q-block{{flex:1 1 0;min-height:0;display:flex;flex-direction:column;padding:1.5mm 0 0}}
.q-top{{flex:1;display:flex;align-items:stretch;gap:3mm;min-height:0}}
.q-num{{width:8mm;height:8mm;flex-shrink:0;border:1.5px solid #000;background:#fff;
       display:flex;align-items:center;justify-content:center;
       font-size:12pt;font-weight:700}}
.q-body{{flex:1;display:flex;flex-direction:column;min-height:0}}
.q-text{{font-size:11.5pt;line-height:1.75;flex-shrink:0;margin-bottom:1mm}}
.mixed-num{{display:inline-block;vertical-align:middle;white-space:nowrap;margin:0 2px;line-height:1}}
.mixed-int{{display:inline-block;vertical-align:middle;font-size:11.5pt;line-height:1;margin-right:1px}}
.frac{{display:inline-block;vertical-align:middle;text-align:center;
      font-size:9pt;line-height:1.1;margin:0 1px}}
.frac-num{{display:block;border-bottom:1px solid #333;padding:0 3px 0.5px;
          min-width:12px;text-align:center;line-height:1.25}}
.frac-den{{display:block;padding:0.5px 3px 0;min-width:12px;
          text-align:center;line-height:1.25}}
.q-work{{flex:1;min-height:5mm}}
.q-answer-row{{display:flex;justify-content:flex-end;align-items:flex-end;
              flex-shrink:0;margin-bottom:1.5mm}}
.ans-line{{width:55mm;border-bottom:1.5px solid #000;display:flex;
          align-items:flex-end;padding-bottom:1mm}}
.ans-label{{font-size:10.5pt;padding-left:1mm;white-space:nowrap}}
.footer{{border-top:0.5px solid #aaa;padding:1.5mm 0;text-align:center;
        font-size:7pt;color:#999;flex-shrink:0}}
/* ── 印刷ボタン（印刷時は非表示） ── */
.print-bar{{
  position:sticky; top:0; z-index:100;
  background:#1a7f37; padding:10px 16px;
  text-align:center; margin-bottom:8px;
  display:block;
}}
.print-bar button{{
  background:transparent; border:2px solid white;
  color:white; font-size:1.1rem; font-weight:bold;
  padding:8px 32px; border-radius:6px; cursor:pointer;
  font-family:inherit;
}}
.print-bar button:hover{{ background:rgba(255,255,255,0.15); }}
@media print{{
  @page{{ size:A4; margin:0 !important; }}
  .print-bar{{ display:none !important; }}
  body{{ margin:0; padding:7mm 14mm 5mm; background:#fff; }}
  html{{ background:#fff; }}
}}
/* 複数ページの区切り */
.page-wrap{{
  width:210mm; height:297mm;
  background:#fff;
  display:flex; flex-direction:column;
  padding:7mm 14mm 5mm;
  margin:0 auto 20px;
  box-shadow:0 2px 12px rgba(0,0,0,0.15);
  overflow:hidden;
}}
@media print{{
  .page-wrap{{
    box-shadow:none; margin:0; padding:7mm 14mm 5mm;
    height:285mm !important;
    min-height:unset !important;
    page-break-after:always;
    overflow:hidden;
  }}
  .page-wrap:last-child{{ page-break-after:avoid; }}
  /* フッターを確実に底に固定 */
  .page-wrap .footer{{ margin-top:auto; }}
}}
</style>
</head>
<body style="background:#e8e8e8;padding:16px 0;display:block;width:100%;min-height:auto;">

<div class="print-bar">
  <button onclick="window.print()">🖨️ このテストを印刷 / PDF保存する</button>
</div>

{"".join(f'<div class="page-wrap">{re.search(r"<body[^>]*>(.*?)</body>", html, re.DOTALL).group(1) if re.search(r"<body[^>]*>(.*?)</body>", html, re.DOTALL) else html}</div>' for html in sheets)}

</body></html>"""

        # iframeとしてStreamlitに埋め込む
        # 高さ：1枚297mm≒1122px + ヘッダー + マージン
        iframe_height = n * 1160 + 100

        components.html(print_html, height=iframe_height, scrolling=True)

        st.markdown("---")
        st.caption(
            "💡 印刷ダイアログで「送信先：PDFに保存」を選択すると、"
            "そのままPDFファイルとして保存できます。"
        )


if __name__ == "__main__":
    main()
