"""Shared visual identity and Streamlit helpers."""
from __future__ import annotations

BRAND = {
    "green": "#1E8E5A", "green_light": "#5CC98E", "green_bg": "#EAF6EF",
    "dark": "#1F2A30", "grey": "#7A8A93", "grey_light": "#E6EAEC",
    "amber": "#E0A030", "red": "#D0533F", "white": "#FFFFFF",
}

CSS = f"""
<style>
:root {{ --gm-green: {BRAND['green']}; --gm-dark: {BRAND['dark']}; }}
.block-container {{ padding-top: 1.6rem; max-width: 1350px; }}
h1, h2, h3 {{ color: {BRAND['dark']}; }}
.gm-hero {{ background: linear-gradient(90deg, {BRAND['dark']} 0%, #23403A 100%); color: white;
           padding: 18px 24px; border-radius: 14px; margin-bottom: 14px; }}
.gm-hero h1 {{ color: white; margin: 0; font-size: 1.7rem; }}
.gm-hero p {{ color: #CFE9DB; margin: 4px 0 0 0; }}
.gm-badge {{ display:inline-block; background:{BRAND['green_bg']}; color:{BRAND['green']};
            border:1px solid {BRAND['green_light']}; padding:2px 10px; border-radius:999px;
            font-size:0.8rem; font-weight:600; margin-right:6px; }}
.gm-warn {{ background:#FFF6E5; border-left:4px solid {BRAND['amber']}; padding:8px 12px;
           border-radius:6px; font-size:0.88rem; }}
div[data-testid="stMetricValue"] {{ font-size: 1.55rem; }}
div[data-testid="stMetric"] {{ background: white; border: 1px solid {BRAND['grey_light']};
           border-left: 5px solid {BRAND['green']}; border-radius: 10px; padding: 10px 14px; }}
</style>
"""


def header(st, title: str, subtitle: str):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f"<div class='gm-hero'><h1>🌿 {title}</h1><p>{subtitle}</p></div>", unsafe_allow_html=True)


DISCLAIMER = ("Impacts environnementaux = <b>estimations</b> modélisées du dataset officiel ; "
              "qualité = <b>proxy</b> issu de benchmarks (indicateur de capacité, pas une probabilité de réussite).")
