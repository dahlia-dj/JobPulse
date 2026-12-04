from __future__ import annotations
import html
import io
import math
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
import db

ASSETS = Path(__file__).parent / "assets"
LOGO_SVG = (ASSETS / "logo.svg").read_text(encoding="utf-8").replace('width="128" height="128"', 'width="40" height="40"')
POWERBI_URL = os.environ.get("POWERBI_URL", "").strip()
NIVEAUX = {f"{k} (≥ {v} %)": v for k, v in db.SEUILS.items()}
PAGE = 10  # offres affichées par clic sur « Afficher plus »

st.set_page_config(page_title="JobPulse · offres data", page_icon=str(ASSETS / "logo.png"), layout="wide",
                   initial_sidebar_state="auto")

GREEN, ACC, VIOLET, AMBER, RED, MUTED = "#34d399", "#38bdf8", "#a78bfa", "#fbbf24", "#f87171", "#8b98a9"
st.markdown(f"""
<style>
.block-container {{padding-top: 2.6rem; padding-bottom: 2rem;}}
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"] .jp-card) {{background:#161b26;}}
.jp-h {{font-size:1.12rem; font-weight:700; color:#e6edf3; margin:0 0 2px 0;}}
.jp-sub {{font-size:.84rem; color:{MUTED};}}
.jp-resume {{background:linear-gradient(90deg,rgba(56,189,248,.10),rgba(129,140,248,.08)); border:1px solid rgba(56,189,248,.35);
             border-radius:12px; padding:13px 18px; font-size:1rem; line-height:1.6; color:#e6edf3; margin-bottom:6px;}}
.jp-resume b.a {{color:{ACC};}} .jp-resume b.g {{color:{GREEN};}} .jp-resume b.y {{color:{AMBER};}} .jp-resume b.v {{color:{VIOLET};}}
.jp-kpis {{display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin:8px 0 12px 0;}}
.jp-kpi {{background:#121925; border:1px solid #232a38; border-radius:12px; padding:12px 14px;}}
.jp-kpi .l {{font-size:.72rem; color:{MUTED}; text-transform:uppercase; letter-spacing:.05em;}}
.jp-kpi .v {{font-size:clamp(1.25rem, 1.9vw, 1.85rem); font-weight:800; line-height:1.2; margin:2px 0; white-space:nowrap;}}
.jp-kpi .s {{font-size:.8rem; color:#c9d3df; line-height:1.35;}}
.jp-fams {{display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-top:6px;}}
.jp-fam {{background:#121925; border:1px solid #232a38; border-radius:10px; padding:9px 12px;}}
.jp-fam .n {{font-size:.88rem; font-weight:600;}} .jp-fam b {{font-size:1.3rem; color:{GREEN};}}
.jp-track {{height:6px; background:#1d2331; border-radius:3px; margin-top:5px;}} .jp-track div {{height:6px; border-radius:3px;}}
.jp-offer {{display:flex; gap:16px; align-items:center;}}
.jp-offer .t {{font-size:1.05rem; font-weight:700; color:#e6edf3;}}
.jp-offer .m {{font-size:.86rem; color:{MUTED}; margin:3px 0 6px 0;}}
.jp-chip {{display:inline-block; padding:1px 9px; margin:2px 4px 2px 0; border-radius:10px; font-size:.78rem; white-space:nowrap;
           background:#1d2433; color:#c9d3df; border:1px solid #2a3344;}}
.jp-chip.ok {{background:rgba(52,211,153,.13); color:{GREEN}; border-color:rgba(52,211,153,.45);}}
.jp-pill {{display:inline-block; padding:1px 9px; border-radius:10px; font-size:.74rem; font-weight:700; margin-right:5px; white-space:nowrap;}}
.jp-new {{background:rgba(52,211,153,.15); color:{GREEN};}} .jp-multi {{background:rgba(129,140,248,.15); color:#818cf8;}}
.jp-sal {{background:rgba(251,191,36,.12); color:{AMBER};}} .jp-nosal {{background:#1d2433; color:{MUTED};}}
.jp-off {{background:rgba(248,113,113,.14); color:{RED};}}
.jp-tbl {{width:100%; border-collapse:collapse; font-size:.9rem; border:none !important;}}
.jp-tbl tr, .jp-tbl th, .jp-tbl td {{border-left:none !important; border-right:none !important; border-top:none !important; background:transparent;}}
.jp-tbl th {{text-align:left; color:{MUTED}; font-size:.72rem; text-transform:uppercase; letter-spacing:.04em; padding:7px 8px;
             border-bottom:1px solid #232a38; font-weight:600;}}
.jp-tbl td {{padding:9px 8px; border-bottom:1px solid #1d2331; vertical-align:middle; color:#e6edf3;}}
.jp-tbl tr.sel td {{background:rgba(56,189,248,.07);}} .jp-tbl tr.dim td {{opacity:.55;}}
.jp-bars .r {{display:grid; grid-template-columns:minmax(70px,120px) minmax(60px,1fr) 46px auto; align-items:center;
             column-gap:10px; padding:4px 0;}}
.jp-bars.court .r {{grid-template-columns:minmax(70px,120px) minmax(60px,1fr) 40px;}}
.jp-bars .k {{text-align:right; font-size:.86rem; line-height:1.15;}}
.jp-bars .b {{height:18px; background:#1d2331; border-radius:5px;}} .jp-bars .b div {{height:18px; border-radius:5px;}}
.jp-bars .p {{font-weight:700; font-size:.86rem; white-space:nowrap;}}
.jp-bars .x {{font-size:.8rem; white-space:nowrap;}}
.jp-num {{white-space:nowrap;}}
[data-testid="stMultiSelect"] [data-baseweb="select"] > div {{max-height:170px; overflow-y:auto;}}
.jp-btn {{display:inline-block; background:{ACC}; color:#05202e !important; font-weight:700; border-radius:8px; padding:6px 12px;
          text-decoration:none !important; white-space:nowrap; font-size:.86rem;}}
.jp-btn.off {{background:#1d2433; color:{MUTED} !important; font-weight:400;}}
.jp-pick {{background:#0f141d; border:1px solid #2a3344; border-radius:10px; padding:9px 12px; margin-bottom:8px; font-size:.9rem;}}
.jp-alert {{background:rgba(248,113,113,.07); border:1px solid rgba(248,113,113,.35); border-radius:12px; padding:11px 16px;
            color:#fecaca; font-size:.95rem; margin-bottom:8px;}}
.jp-box {{border-radius:10px; padding:10px 12px; font-size:.85rem; line-height:1.45;}}
.jp-mob {{display:none;}}
[data-testid="stFileUploaderDropzoneInstructions"] > div > span {{display:none;}}
[data-testid="stFileUploaderDropzoneInstructions"] > div::before {{content:"Dépose ton fichier ici"; font-size:.9rem;}}
[data-testid="stFileUploaderDropzoneInstructions"] small {{display:none;}}
[data-testid="stFileUploaderDropzone"] button {{font-size:0;}}
[data-testid="stFileUploaderDropzone"] button::after {{content:"Parcourir"; font-size:.9rem;}}
@media (max-width: 760px) {{
  .jp-kpis, .jp-fams {{grid-template-columns:1fr 1fr;}}
  .jp-kpi .v {{font-size:1.45rem;}}
  .jp-offer {{flex-direction:column; align-items:flex-start; gap:6px;}}
  .jp-bars .r {{grid-template-columns:90px minmax(40px,1fr) 42px;}} .jp-bars .x {{grid-column:2 / 4; font-size:.74rem;}}
  .jp-hide-m {{display:none;}}
  .jp-desk {{display:none;}} .jp-mob {{display:block;}}
}}
</style>""", unsafe_allow_html=True)


# mise en forme
def esc(x) -> str:
    return html.escape(str(x)) if x is not None and x == x else ""


def nombre(x) -> str:
    return f"{int(round(x)):,}".replace(",", " ") if x is not None and x == x else "—"


def euros(x) -> str:
    return nombre(x) + " €" if x is not None and x == x else "—"


def pct(x) -> str:
    return f"{round(x)} %"


def num(x):
    return None if x is None or x != x else float(x)


def salaire_txt(lo, hi) -> str | None:
    lo, hi = num(lo), num(hi)
    if lo is None and hi is None:
        return None
    if lo is None or hi is None or round(lo) == round(hi):
        return euros(lo if lo is not None else hi)
    return f"{euros(lo)} – {euros(hi)}"


def atteint(lo, hi, cible) -> bool | None:
    lo, hi = num(lo), num(hi)
    haut = hi if hi is not None else lo
    return None if not cible or haut is None else haut >= cible


def salaire_html(lo, hi, cible) -> str:
    s = salaire_txt(lo, hi)
    if s is None:
        return '<span class="jp-pill jp-nosal">Salaire non communiqué</span>'
    out = f'<span class="jp-pill jp-sal">{s} / an</span>'
    a = atteint(lo, hi, cible)
    if a is not None:
        out += (f'<span style="font-size:.82rem;color:{GREEN if a else RED};white-space:nowrap">'
                f'{"✓ atteint ta cible" if a else "✗ sous ta cible"}</span>')
    return out


_HF = re.compile(r"\s*[(\[]?\s*\b(?:h\s*/\s*f|f\s*/\s*h|h\s*/\s*f\s*/\s*x)\b\s*[)\]]?", re.I)


def titre(t: str) -> str:
    t = str(t or "").strip()
    nettoye = _HF.sub("", t).strip(" -–/·,")
    return (nettoye + " (H/F)") if nettoye != t and nettoye else (nettoye or t)


def entreprise(x) -> str:
    return "Entreprise non communiquée" if not x or x == db.INCONNU else str(x)


def lieu(city, region) -> str:
    if city:
        return str(city)
    return str(region) if region and region != db.INCONNU else "Lieu non précisé"


def niveau(score: float) -> tuple[str, str]:
    if score >= db.SEUILS["Très bonne"]:
        return "Très bonne", GREEN
    if score >= db.SEUILS["Bonne"]:
        return "Bonne", ACC
    return "Partielle", MUTED


def anneau(score: float, taille: int = 64) -> str:
    r = taille / 2 - 6
    c = 2 * math.pi * r
    _, col = niveau(score)
    m = taille / 2
    return (f'<svg width="{taille}" height="{taille}" viewBox="0 0 {taille} {taille}" style="flex:none">'
            f'<circle cx="{m}" cy="{m}" r="{r}" stroke="#232a38" stroke-width="6" fill="none"/>'
            f'<circle cx="{m}" cy="{m}" r="{r}" stroke="{col}" stroke-width="6" fill="none" stroke-linecap="round" '
            f'stroke-dasharray="{c * min(score, 100) / 100:.1f} {c:.1f}" transform="rotate(-90 {m} {m})"/>'
            f'<text x="{m}" y="{m + 6}" font-size="17" font-weight="800" fill="{col}" text-anchor="middle">'
            f'{score:.0f}%</text></svg>')


def barres(lignes: list[tuple[str, float, str, str, str]], vmax: float) -> str:
    out = ['<div class="jp-bars%s">' % ("" if any(l[4] for l in lignes) else " court")]
    for k, v, col, vt, extra in lignes:
        w = 100 * v / vmax if vmax else 0
        out.append(f'<div class="r"><span class="k">{esc(k)}</span><div class="b"><div style="width:{w:.0f}%;'
                   f'background:{col}"></div></div><span class="p">{vt}</span>'
                   + (f'<span class="x">{extra}</span>' if extra else "") + "</div>")
    return "".join(out) + "</div>"


def md(html_body: str, cible=None) -> None:
    (cible or st).markdown(re.sub(r"\s*\n\s*", " ", html_body), unsafe_allow_html=True)


def carte(html_body: str) -> None:
    with st.container(border=True):
        md('<span class="jp-card"></span>' + html_body)


# Données de base
try:
    FV = db.filter_values()
    CATALOGUE = db.skills()
    MAJ = db.last_update()
except Exception as exc:  # base indisponible : message clair plutôt qu'une trace Python
    st.error("Impossible de se connecter à l'entrepôt de données. Vérifie que PostgreSQL est démarré "
             f"puis recharge la page.\n\nDétail : {exc}")
    st.stop()

ss = st.session_state
ss.setdefault("favoris", {})       # offer_id -> informations gardées (pour l'export CSV)
ss.setdefault("profil", [])
ss.setdefault("nb_aff", PAGE)
ss.setdefault("niveau", list(NIVEAUX)[1])
for k in ("f_metiers", "f_regions", "f_contrats", "f_exp", "f_sources"):
    ss.setdefault(k, [])

# Barre latérale
with st.sidebar:
    st.markdown(f'<div style="display:flex;align-items:center;gap:10px">{LOGO_SVG}'
                '<span style="font-size:1.6rem;font-weight:700;color:#e6edf3">JobPulse</span></div>',
                unsafe_allow_html=True)
    st.caption("Les offres data faites pour toi")
    st.markdown("**Affiner ma recherche**")
    st.caption("S'applique aux offres de « Mon Profil Matcher »")
    metiers = st.multiselect("Métier", FV["metiers"], key="f_metiers", placeholder="Tous")
    regions = st.multiselect("Région", FV["regions"], key="f_regions", placeholder="Toutes")
    contrats = st.multiselect("Type de contrat", FV["contrats"], key="f_contrats", placeholder="Tous")
    experiences = st.multiselect("Expérience", FV["experiences"], key="f_exp", placeholder="Toutes")
    sources = st.multiselect("Source", FV["sources"], key="f_sources", placeholder="Toutes")
    if POWERBI_URL:
        st.markdown(f'<div class="jp-box" style="background:rgba(56,189,248,.08);border:1px solid rgba(56,189,248,.35);'
                    f'color:#bae6fd;margin-top:8px"><b style="color:{ACC}"> Analyse du marché</b><br> '
                    f'<a href="{esc(POWERBI_URL)}" target="_blank" rel="noopener" style="color:{ACC}">'
                    'ouvrir le rapport Power BI ↗</a></div>', unsafe_allow_html=True)

P = db.filtres(contrats, experiences, sources)
SEUIL = NIVEAUX.get(ss["niveau"], db.SEUILS["Bonne"])

# Libellés fixes : un libellé qui change (ex. « Mes favoris (3) ») ferait revenir Streamlit au premier onglet.
tab_match, tab_fav = st.tabs(["Mon Profil Matcher", "Mes favoris"])


# Favoris 
def fiche(o) -> dict:
    #Informations gardées pour un favori (et exportées en CSV).
    return {"offer_id": o["offer_id"], "offre": titre(o["title"]), "entreprise": entreprise(o["company_name"]),
            "ville": lieu(o["city"], o["region"]), "contrat": o["contract_label"],
            "salaire_min": num(o["salary_annual_min"]), "salaire_max": num(o["salary_annual_max"]),
            "source": o["source_name"], "score": round(float(o.get("score", 0) or 0)), "lien": o["url"] or "",
            "ajoutee_le": datetime.now().strftime("%d/%m/%Y %H:%M")}


def basculer_favori(rec: dict) -> None:
    fav = ss["favoris"]
    if rec["offer_id"] in fav:
        del fav[rec["offer_id"]]
    else:
        fav[rec["offer_id"]] = rec


def plus_offres() -> None:
    ss["nb_aff"] += PAGE


def regler(**valeurs) -> None:
    #Rappel de bouton : modifie des filtres ou le niveau de correspondance
    for k, v in valeurs.items():
        ss[k] = v
    ss["nb_aff"] = PAGE


# Mon Profil Matcher
def phrase_metier(m: list[str]) -> str:
    return f"de {m[0]}" if len(m) == 1 else "data des métiers choisis" if m else "data"


def phrase_region(r: list[str]) -> str:
    if not r:
        return "en France"
    if len(r) > 1:
        return "dans les régions choisies"
    x = r[0]
    if x in ("Hauts-de-France", "Pays de la Loire"):
        return f"dans les {x}"
    if x == "Grand Est":
        return "dans le Grand Est"
    if x in ("La Réunion", "Martinique", "Guadeloupe", "Mayotte"):
        return f"à {x}" if x != "Martinique" else "en Martinique"
    return f"en {x}"


with tab_match:
    tout = db.offres_analysables(P)                      
    marche = db.marche_par_region(P, metiers)             
    resume_zone = st.empty()                              

    #  Mon profil (pleine largeur)
   
    with st.container(border=True):
        st.markdown('<span class="jp-card"></span><div class="jp-h">1 · Ton profil</div>', unsafe_allow_html=True)
        mode = st.radio("Mode", ["Importer mon CV", " Choisir mes compétences"], horizontal=True,
                        label_visibility="collapsed", key="mode")
        p1, p2, p3 = st.columns([1.3, 1.7, 0.9], gap="medium")
        with p1:
            if not mode.startswith("Importer"):
                st.caption("Choisis tes compétences dans la liste ci-contre ")
            else:
                fichier = st.file_uploader("Ton CV (PDF, 5 Mo max.)", type=["pdf"], key="cv",
                                           help="Le fichier est lu en mémoire puis oublié : il n'est jamais enregistré.")
                if fichier is not None and ss.get("cv_id") != fichier.file_id:
                    ss["cv_id"] = fichier.file_id
                    try:
                        import cv
                        trouvees, n_car = cv.skills_from_cv(fichier.getvalue())
                        reconnues = [s for s in trouvees if s in CATALOGUE]
                        ss["cv_info"] = {"nom": fichier.name, "n": len(reconnues), "car": n_car}
                        if reconnues:
                            ss["profil"] = sorted(set(ss["profil"]) | set(reconnues))
                    except Exception as exc:
                        ss["cv_info"] = {"nom": fichier.name, "erreur": str(exc)}
                info = ss.get("cv_info")
                if info:
                    if "erreur" in info:
                        st.error(f"Lecture de « {info['nom']} » impossible : le fichier est peut-être protégé ou "
                                 "endommagé. Choisis tes compétences dans la liste.")
                    elif info["car"] < 50:
                        st.warning(f"« {info['nom']} » ne contient presque pas de texte ({info['car']} caractères lus) : "
                                   "c'est sans doute une image scannée. Choisis tes compétences dans la liste, ou importe "
                                   "un PDF exporté depuis Word / Google Docs.")
                    elif info["n"] == 0:
                        st.info(f"Aucune des {len(CATALOGUE)} compétences du catalogue n'a été trouvée dans "
                                f"« {info['nom']} ». Ajoute-les ci-dessous : la recherche propose les noms exacts "
                                "(ex. « Power BI », « scikit-learn »).")
                    else:
                        st.success(f"✔ {info['n']} compétence(s) reconnue(s)")
        with p2:
            profil = st.multiselect(f"Tes compétences (modifiables · {len(CATALOGUE)} au catalogue)", CATALOGUE,
                                    key="profil", placeholder="Ex. Python, SQL, Power BI…")
        with p3:
            cible = st.number_input("Salaire annuel visé (€, facultatif)", min_value=0, max_value=300_000, step=1_000,
                                    value=0, key="cible", help="0 = pas de cible")
            st.selectbox("Correspondance minimale", list(NIVEAUX), key="niveau",
                         help="Seuil à partir duquel une offre est dite « compatible ».")

    col_pos = st.container()

    cible = int(cible) or None
    sc_tout = db.scorer(tout, profil)
    dans_metier = sc_tout[sc_tout["job_family_label"].isin(metiers)] if metiers else sc_tout
    sc = dans_metier[dans_metier["region"].isin(regions)] if regions else dans_metier
    comp = sc[sc["score"] >= SEUIL].copy()
    n_an, n_comp = len(sc), len(comp)
    peu = n_an < 5                                         # trop peu d'offres : pas de pourcentages
    m_sel = marche[marche["region"].isin(regions)] if regions else marche
    n_en_ligne = int(m_sel["offres"].sum())

    # Aucun profil : accueil
    if not profil:
        with col_pos:
            carte(f"""<div style="text-align:center;padding:30px 10px">
<div style="font-size:2.6rem"></div><div class="jp-h" style="font-size:1.35rem;margin:6px 0">Trouve les offres data faites pour toi</div>
<div style="color:#c9d3df;line-height:1.6">Importe ton CV en PDF ou choisis tes compétences :<br>JobPulse les compare aux
<b>{nombre(n_an)}</b> offres en ligne aux compétences détaillées{' pour ces filtres' if (metiers or regions or contrats or experiences or sources) else ''}.</div>
<div class="jp-sub" style="margin-top:12px"></div></div>""")

    else:
        # Compétences 
        demande = db.demande_competences(sc, 10)
        manquantes = [c for c in db.demande_competences(sc, 40)["competence"] if c not in profil][:10]
        g = db.gains(sc, profil, SEUIL, manquantes)
        meilleure = max(g.items(), key=lambda kv: kv[1]) if g and max(g.values()) > 0 else None

        # salaire des offres compatibles
        haut = comp["salary_annual_max"].fillna(comp["salary_annual_min"])
        sal_n = int(haut.notna().sum())
        sal_ok = sal_n >= 5
        part_cible = float((haut.dropna() >= cible).mean()) if (cible and sal_n) else None
        med = comp["salary_annual_avg"].median() if sal_ok else None

        # bandeau « En résumé »
        if n_en_ligne == 0:
            texte = f"Aucune offre {phrase_metier(metiers)} n'est en ligne {phrase_region(regions)} avec ces filtres."
        else:
            texte = (f'<b class="a">{nombre(n_en_ligne)} offres {esc(phrase_metier(metiers))}</b> sont en ligne '
                     f'{esc(phrase_region(regions))}. ')
            if n_an == 0:
                texte += "Aucune ne détaille assez ses compétences pour être comparée à ton profil."
            else:
                texte += f'Ton profil correspond à <b class="g">{nombre(n_comp)}</b> des {nombre(n_an)} offres analysables'
                texte += f" ({pct(100 * n_comp / n_an)})" if not peu else ""
                n_new = int(comp["nouvelle"].sum())
                texte += f", dont {nombre(n_new)} nouvelle{'s' if n_new > 1 else ''} à la dernière collecte. " if n_new else ". "
                if cible and sal_ok:
                    texte += (f'<b class="y">{pct(100 * part_cible)}</b> des offres compatibles chiffrées atteignent '
                              f'ta cible de {euros(cible)}. ')
                elif cible:
                    texte += f"Trop peu d'offres compatibles affichent un salaire pour situer ta cible ({sal_n}). "
                if meilleure:
                    texte += (f'Apprendre <b class="v">{esc(meilleure[0])}</b> t\'ouvrirait '
                              f'<b class="g">{nombre(meilleure[1])}</b> offres compatibles de plus.')
        md(f'<div class="jp-resume"><b class="a">En résumé</b> — {texte}</div>', resume_zone)

        # 2·Ton positionnement
        with col_pos:
            filtres_txt = " · ".join(x for x in [", ".join(metiers), ", ".join(regions), ", ".join(contrats),
                                                  ", ".join(experiences), ", ".join(sources)] if x) or "aucun"
            if peu:
                kpis = f"""<div class="jp-alert" style="background:rgba(251,191,36,.08);border-color:rgba(251,191,36,.4);color:#fde68a">
 <b>Peu d'offres pour ces filtres</b> ({nombre(n_en_ligne)} en ligne, dont {nombre(n_an)} aux compétences détaillées) :
les pourcentages ne sont pas affichés en dessous de 5 offres. Élargis la région ou le métier pour une analyse fiable.</div>"""
            else:
                n_tres = int((comp["score"] >= db.SEUILS["Très bonne"]).sum())
                k3 = ((f"Ta cible de {euros(cible)}", pct(100 * part_cible) if sal_ok else "—",
                       f"des offres compatibles chiffrées l'atteignent ({sal_n} offres · médiane {euros(med)})" if sal_ok
                       else f"pas assez d'offres compatibles chiffrées ({sal_n})")
                      if cible else
                      ("Salaire médian", euros(med) if sal_ok else "—",
                       f"des offres compatibles ({sal_n} affichent un salaire)" if sal_ok
                       else f"pas assez d'offres compatibles chiffrées ({sal_n})"))
                maj_txt = f"{MAJ:%d/%m}" if MAJ is not None else "dernière collecte"
                kpis = f"""<div class="jp-kpis">
<div class="jp-kpi"><div class="l">Offres compatibles</div><div class="v" style="color:{GREEN}">{nombre(n_comp)}</div>
<div class="s">dont <b>{nombre(n_tres)}</b> très bonnes correspondances</div></div>
<div class="jp-kpi"><div class="l">Nouvelles</div><div class="v">{nombre(comp['nouvelle'].sum())}</div>
<div class="s">offres compatibles vues pour la 1<sup>re</sup> fois le {maj_txt}</div></div>
<div class="jp-kpi"><div class="l">{k3[0]}</div><div class="v" style="color:{AMBER}">{k3[1]}</div><div class="s">{k3[2]}</div></div>
<div class="jp-kpi"><div class="l">Sans doublon</div><div class="v" style="color:#818cf8">{nombre(comp['is_merged'].sum())}</div>
<div class="s">offres vues sur plusieurs sites, affichées une seule fois</div></div></div>"""
            fams = comp[comp["job_family_label"] != "Autre"]["job_family_label"].value_counts().head(4)
            fams_html = ""
            if len(fams):
                fams_html = ('<div class="jp-sub" style="margin-top:4px">Les métiers où ton profil correspond le plus</div>'
                             '<div class="jp-fams">' + "".join(
                                 f'<div class="jp-fam"><div class="n">{esc(k)}</div><b>{v}</b> '
                                 f'<span class="jp-sub">offres compatibles</span><div class="jp-track"><div style="width:'
                                 f'{100 * v / fams.iloc[0]:.0f}%;background:{GREEN}"></div></div></div>'
                                 for k, v in fams.items()) + "</div>")
            carte(f"""<div class="jp-h">2 · Ton positionnement</div><div class="jp-sub">sur les {nombre(n_an)} offres en ligne aux
compétences détaillées · filtres : {esc(filtres_txt)}</div>{kpis}{fams_html}""")

        # 3·Les offres
        st.write("")
        st.markdown(f'<div class="jp-h" style="font-size:1.2rem">3 · Les offres qui te correspondent '
                    f'<span class="jp-sub" style="font-weight:400">— {nombre(n_comp)} offres</span></div>',
                    unsafe_allow_html=True)
        h2, h3, h4, _ = st.columns([1.1, 1, 1, 1.6], vertical_alignment="center")
        tri = h2.selectbox("Trier", ["Correspondance", "Plus récentes", "Salaire"], label_visibility="collapsed")
        f_cible = h3.checkbox("Salaire ≥ ma cible", disabled=not cible,
                              help=None if cible else "Indique un salaire visé dans ton profil.")
        f_new = h4.checkbox("Nouvelles uniquement")

        vue = comp
        if f_cible and cible:
            vue = vue[vue["salary_annual_max"].fillna(vue["salary_annual_min"]) >= cible]
        if f_new:
            vue = vue[vue["nouvelle"]]
        ordre = {"Correspondance": (["score", "nb_communes", "date_publication"], [False, False, False]),
                 "Plus récentes": (["date_publication", "score"], [False, False]),
                 "Salaire": (["salary_annual_max", "score"], [False, False])}[tri]
        vue = vue.sort_values(by=ordre[0], ascending=ordre[1], na_position="last")

        if n_comp == 0:
            # Aucune offre compatible : solutions
            partielles = int(((sc["score"] >= db.SEUILS["Partielle"]) & (sc["score"] < SEUIL)).sum())
            sans_region = int((dans_metier["score"] >= SEUIL).sum()) if regions else 0
            hors_metier = sc_tout[sc_tout["region"].isin(regions)] if regions else sc_tout
            sans_metier = int((hors_metier["score"] >= SEUIL).sum()) if metiers else 0
            carte(f"""<div style="text-align:center;padding:8px"><div style="font-size:2rem">🔍</div>
<div class="jp-h">Aucune offre ne te correspond à {SEUIL} % ou plus</div>
<div class="jp-sub">{nombre(n_en_ligne)} offres en ligne pour ces filtres, dont {nombre(n_an)} aux compétences détaillées.</div></div>""")
            b = st.columns(3)
            if SEUIL > db.SEUILS["Partielle"] and partielles:
                b[0].button(f"Voir les {partielles} correspondances partielles", use_container_width=True,
                            on_click=regler, kwargs={"niveau": list(NIVEAUX)[2]})
            if sans_region:
                b[1].button(f"Retirer le filtre région : {sans_region} offres compatibles", use_container_width=True,
                            on_click=regler, kwargs={"f_regions": []})
            if sans_metier:
                b[2].button(f"Retirer le filtre métier : {sans_metier} offres compatibles", use_container_width=True,
                            on_click=regler, kwargs={"f_metiers": []})
            if meilleure:
                st.caption(f"Autre piste : ajouter **{meilleure[0]}** à ton profil t'ouvrirait {meilleure[1]} offre(s).")
        elif vue.empty:
            st.info("Aucune offre compatible avec ces options (salaire ou nouveauté). Décoche-les pour tout revoir.")
        else:
            mine = set(profil)
            for _, o in vue.head(ss["nb_aff"]).iterrows():
                lab, col = niveau(o["score"])
                have = [s for s in o["competences"] if s in mine]
                miss = [s for s in o["competences"] if s not in mine]
                chips = ("".join(f'<span class="jp-chip ok">✓ {esc(s)}</span>' for s in have)
                         + "".join(f'<span class="jp-chip">{esc(s)}</span>' for s in miss[:6])
                         + (f'<span class="jp-chip">+{len(miss) - 6}</span>' if len(miss) > 6 else ""))
                badges = (('<span class="jp-pill jp-new">NOUVELLE</span>' if o["nouvelle"] else "")
                          + ('<span class="jp-pill jp-multi">Vue sur plusieurs sites</span>' if o["is_merged"] else ""))
                pub = f"{o['date_publication']:%d/%m/%Y}" if pd.notna(o["date_publication"]) else "—"
                with st.container(border=True):
                    a, b = st.columns([5.4, 1.35], vertical_alignment="center")
                    md(cible=a, html_body=f"""<div class="jp-offer">{anneau(o['score'])}<div style="min-width:0">
<div><span class="t">{esc(titre(o['title']))}</span> {badges}</div>
<div class="m"> {esc(entreprise(o['company_name']))} ·  {esc(lieu(o['city'], o['region']))} ·  {esc(o['contract_label'])}
·  {esc(o['experience_label'])} · publiée le {pub} · via {esc(o['source_name'])}</div>
<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px">{salaire_html(o['salary_annual_min'], o['salary_annual_max'], cible)}
<span style="font-size:.86rem;color:{col};font-weight:700">{lab} correspondance</span>
<span class="jp-sub">— tu as {o['nb_communes']} des {o['nb_demandees']} compétences demandées</span></div>
<div>{chips}</div></div></div>""")
                    if o["url"]:
                        b.link_button("Postuler ↗", o["url"], type="primary", help=f"Ouvre l'annonce sur {o['source_name']}",
                                      use_container_width=True)
                    else:
                        b.button("Annonce indisponible", disabled=True, key=f"nolink_{o['offer_id']}",
                                 use_container_width=True)
                    est_fav = o["offer_id"] in ss["favoris"]
                    b.button("★ Dans mes favoris" if est_fav else "☆ Ajouter aux favoris", key=f"fav_{o['offer_id']}",
                             on_click=basculer_favori, args=(fiche(o),), use_container_width=True)
            reste = len(vue) - ss["nb_aff"]
            if reste > 0:
                _, mid, _ = st.columns([2, 1.2, 2])
                mid.button(f"Afficher {min(PAGE, reste)} offres de plus · {nombre(reste)} restantes",
                           on_click=plus_offres, use_container_width=True)

        # --------------------------------------------------------- régions et compétences
        st.write("")
        g1, g2 = st.columns([1.15, 1], gap="medium")
        with g1:
            par_reg = (dans_metier[dans_metier["score"] >= SEUIL].groupby("region").size().rename("compat"))
            t = (marche[marche["region"] != db.INCONNU].set_index("region").join(par_reg).fillna({"compat": 0})
                 .sort_values(["compat", "offres"], ascending=False))
            top = t.head(8)
            extra = t[t.index.isin(regions) & ~t.index.isin(top.index)]
            t = pd.concat([top, extra])
            vmax = max(t["compat"].max(), 1) if len(t) else 1
            lignes = []
            for reg, r in t.iterrows():
                sel = reg in regions
                sal = euros(r["salaire_median"]) if r["avec_salaire"] >= 5 else "—"
                cdi = pct(100 * r["cdi"] / r["offres"]) if r["offres"] >= 5 else "—"
                lignes.append(f'<tr class="{"sel" if sel else ""}"><td><b>{" " if sel else ""}{esc(reg)}</b></td>'
                              f'<td class="jp-num">{nombre(r["offres"])}</td><td class="jp-hide-m jp-num">{sal}</td><td class="jp-hide-m jp-num">{cdi}</td>'
                              f'<td><div style="display:flex;align-items:center;gap:8px"><div class="jp-track" style="width:90px;'
                              f'margin:0"><div style="width:{100 * r["compat"] / vmax:.0f}%;background:{GREEN}"></div></div>'
                              f'<b>{int(r["compat"])}</b></div></td></tr>')
            corps = ("".join(lignes) if lignes else
                     '<tr><td colspan="5" class="jp-sub">Aucune offre en ligne pour ces filtres.</td></tr>')
            carte(f"""<div class="jp-h"> Où ton profil a-t-il le plus d'opportunités ?</div>
<div class="jp-sub">Offres {esc(phrase_metier(metiers))} en ligne par région · « Te correspondent » : offres compatibles avec ton profil</div>
<table class="jp-tbl" style="margin-top:8px"><tr><th>Région</th><th>Offres</th><th class="jp-hide-m">Salaire médian</th>
<th class="jp-hide-m">CDI</th><th>Te correspondent</th></tr>{corps}</table>
<div class="jp-sub" style="margin-top:8px">Salaire médian et part de CDI affichés à partir de 5 offres.</div>""")
        with g2:
            if peu or demande.empty:
                corps = '<div class="jp-sub" style="margin-top:10px">Pas assez d\'offres analysables pour ces filtres.</div>'
            else:
                lignes = []
                for _, r in demande.iterrows():
                    if r["competence"] in profil:
                        lignes.append((r["competence"], r["pourcentage"], GREEN, pct(r["pourcentage"]),
                                       f'<span style="color:{GREEN}">✓ tu l\'as</span>'))
                    else:
                        gg = g.get(r["competence"], 0)
                        extra = (f'<b style="color:{GREEN}">+{gg}</b> offre{"s" if gg > 1 else ""}' if gg > 0
                                 else f'<span style="color:{VIOLET}">→ à acquérir</span>')
                        lignes.append((r["competence"], r["pourcentage"], VIOLET, pct(r["pourcentage"]), extra))
                corps = barres(lignes, demande["pourcentage"].max())
            carte(f"""<div class="jp-h"> Tes compétences face à la demande</div>
<div class="jp-sub">% des {nombre(n_an)} offres analysables qui citent chaque compétence (hors Adzuna) · « +N offres » : offres
compatibles en plus si tu l'ajoutes à ton profil</div>{corps}""")


# 2.Mes favoris
def charger_csv(fichier) -> tuple[int, str | None]:
    try:
        df = pd.read_csv(io.BytesIO(fichier.getvalue()), sep=";", encoding="utf-8-sig", dtype=str).fillna("")
    except Exception:
        return 0, "Fichier illisible : choisis un fichier CSV exporté depuis JobPulse."
    if "offer_id" not in df.columns:
        return 0, "Ce fichier ne vient pas d'un export JobPulse (colonne « offer_id » absente)."
    n = 0
    for r in df.to_dict("records"):
        if r["offer_id"] and r["offer_id"] not in ss["favoris"]:
            rec = {k: r.get(k, "") for k in ("offer_id", "offre", "entreprise", "ville", "contrat", "source", "lien",
                                             "ajoutee_le")}
            rec["salaire_min"] = num(pd.to_numeric(r.get("salaire_min"), errors="coerce"))
            rec["salaire_max"] = num(pd.to_numeric(r.get("salaire_max"), errors="coerce"))
            rec["score"] = int(pd.to_numeric(r.get("score"), errors="coerce") or 0)
            ss["favoris"][r["offer_id"]] = rec
            n += 1
    return n, None


with tab_fav:
    fav = ss["favoris"]
    frais = db.offres_par_id(list(fav))
    if not frais.empty and ss["profil"]:
        frais = db.scorer(frais, ss["profil"])
    frais = frais.set_index("offer_id") if not frais.empty else frais

    lignes = []
    for oid, rec in fav.items():
        if len(frais) and oid in frais.index:
            o = frais.loc[oid]
            lignes.append({"offer_id": oid, "offre": titre(o["title"]), "entreprise": entreprise(o["company_name"]),
                           "ville": lieu(o["city"], o["region"]), "contrat": o["contract_label"],
                           "smin": num(o["salary_annual_min"]), "smax": num(o["salary_annual_max"]),
                           "source": o["source_name"], "lien": o["url"] or rec.get("lien", ""),
                           "pub": o["date_publication"], "vue": o["vue_le"], "actif": bool(o["is_active"]),
                           "score": float(o["score"]) if "score" in o and ss["profil"] else float(rec.get("score") or 0),
                           "competences": o["competences"]})
        else:  # offre absente de l'entrepôt (supprimée), on garde ce que le favori contenait
            lignes.append({"offer_id": oid, "offre": rec.get("offre", ""), "entreprise": rec.get("entreprise", ""),
                           "ville": rec.get("ville", ""), "contrat": rec.get("contrat", ""), "smin": rec.get("salaire_min"),
                           "smax": rec.get("salaire_max"), "source": rec.get("source", ""), "lien": "", "pub": None,
                           "vue": None, "actif": False, "score": float(rec.get("score") or 0), "competences": []})
    F = pd.DataFrame(lignes)

    # alerte des offres retirées
    if len(F) and (~F["actif"]).any():
        ret = F[~F["actif"]]
        if len(ret) == 1:
            r = ret.iloc[0]
            depuis = f" n'a plus été vue depuis le {r['vue']:%d/%m/%Y}" if r["vue"] is not None else " n'est plus disponible"
            msg = (f"<b>1 offre n'est plus en ligne</b> : « {esc(r['offre'])} » ({esc(r['entreprise'])}){depuis}. "
                   "Inutile d'y postuler.")
        else:
            msg = f"<b>{len(ret)} offres ne sont plus en ligne</b> : elles apparaissent grisées ci-dessous. Inutile d'y postuler."
        st.markdown(f'<div class="jp-alert"> {msg}</div>', unsafe_allow_html=True)

    # chiffres clés
    if len(F):
        milieu = F.apply(lambda r: pd.Series([r["smin"], r["smax"]], dtype=float).mean(), axis=1)
        n_sal = int(milieu.notna().sum())
        n_act = int(F["actif"].sum())
        md(f"""<div class="jp-kpis">
<div class="jp-kpi"><div class="l">Offres favorites</div><div class="v">{len(F)}</div><div class="s">gardées ou rechargées depuis ton CSV</div></div>
<div class="jp-kpi"><div class="l">Score moyen</div><div class="v">{pct(F['score'].mean())}</div>
<div class="s" style="color:{GREEN}">correspondance avec {'ton profil' if ss['profil'] else 'le profil utilisé à l’ajout'}</div></div>
<div class="jp-kpi"><div class="l">Salaire médian des favoris</div><div class="v">{euros(milieu.median()) if n_sal else '—'}</div>
<div class="s">{f"{n_sal} offre{'s' if n_sal > 1 else ''} sur {len(F)} affiche{'nt' if n_sal > 1 else ''} un salaire" if n_sal else "aucun favori n'affiche de salaire"}</div></div>
<div class="jp-kpi"><div class="l">Encore en ligne</div><div class="v">{n_act}/{len(F)}</div>
<div class="s" style="color:{RED if n_act < len(F) else GREEN}">{f"{len(F) - n_act} offre(s) retirée(s) depuis ta sélection" if n_act < len(F) else "toutes encore en ligne"}</div></div></div>""")

    # liste et actions
    with st.container(border=True):
        st.markdown('<span class="jp-card"></span>', unsafe_allow_html=True)
        st.markdown('<div class="jp-h">Mes offres favorites</div>', unsafe_allow_html=True)
        t2, t3, t4, t5 = st.columns([1, 1, 1, 1.5], vertical_alignment="center")
        export = pd.DataFrame(list(fav.values()))
        t2.download_button(" Exporter en CSV", export.to_csv(index=False, sep=";").encode("utf-8-sig"),
                           file_name=f"jobpulse_favoris_{datetime.now():%Y%m%d}.csv", mime="text/csv",
                           type="primary", disabled=not fav, use_container_width=True)
        with t3.popover(" Recharger un CSV", use_container_width=True):
            f_csv = st.file_uploader("Export JobPulse (.csv)", type=["csv"], key="csv_fav")
            if f_csv is not None and ss.get("csv_id") != f_csv.file_id:
                ss["csv_id"] = f_csv.file_id
                n, err = charger_csv(f_csv)
                ss["csv_msg"] = ("error", err) if err else ("success", f"{n} offre(s) ajoutée(s) à tes favoris.")
                st.rerun()
            if ss.get("csv_msg"):
                getattr(st, ss["csv_msg"][0])(ss["csv_msg"][1])
        if t4.button("Vider la liste", disabled=not fav, use_container_width=True):
            ss["favoris"] = {}
            st.rerun()
        a_retirer = t5.multiselect("Retirer", options=list(fav), label_visibility="collapsed",
                                   format_func=lambda i: f"{fav[i].get('offre', '')} — {fav[i].get('entreprise', '')}",
                                   placeholder="Retirer certaines offres…", disabled=not fav)
        if a_retirer:
            for i in a_retirer:
                fav.pop(i, None)
            st.rerun()

        if F.empty:
            st.info("Aucune offre en favori pour l'instant. Ajoute-en depuis « Mon Profil Matcher », "
                    "ou recharge un fichier exporté lors d'une visite précédente.")
        else:
            F = F.sort_values(["actif", "score"], ascending=False)
            rows, cards = [], []
            for _, r in F.iterrows():
                lab, col = niveau(r["score"])
                col = col if r["actif"] else MUTED
                sal = salaire_txt(r["smin"], r["smax"]) or '<span class="jp-sub">Salaire non communiqué</span>'
                pub = f" · publiée le {r['pub']:%d/%m/%Y}" if r["pub"] is not None and pd.notna(r["pub"]) else ""
                if r["actif"]:
                    statut = '<span class="jp-pill jp-new">● En ligne</span>'
                    action = (f'<a class="jp-btn" href="{esc(r["lien"])}" target="_blank" rel="noopener" title="Ouvre l\'annonce sur {esc(r["source"])}">'
                              'Postuler ↗</a>' if r["lien"]
                              else '<span class="jp-btn off">Annonce indisponible</span>')
                else:
                    vu = f"depuis le {r['vue']:%d/%m}" if r["vue"] is not None and pd.notna(r["vue"]) else ""
                    statut = f'<span style="color:{RED};font-size:.82rem">● Plus en ligne</span><div class="jp-sub" style="font-size:.74rem">{vu}</div>'
                    action = '<span class="jp-btn off">Annonce retirée</span>'
                score_html = (f'<div style="display:flex;align-items:center;gap:8px"><div class="jp-track" style="width:70px;margin:0;'
                              f'flex:none"><div style="width:{min(r["score"], 100):.0f}%;background:{col}"></div></div>'
                              f'<b style="white-space:nowrap">{r["score"]:.0f} %</b></div>')
                rows.append(f'<tr class="{"" if r["actif"] else "dim"}"><td><b>{esc(r["offre"])}</b><div class="jp-sub" '
                            f'style="font-size:.8rem;margin-top:2px"> {esc(r["entreprise"])} · {esc(r["ville"])} · '
                            f'{esc(r["contrat"])}</div><div class="jp-sub" style="font-size:.74rem">via {esc(r["source"])}{pub}'
                            f'</div></td><td>{sal}</td><td>{score_html}</td><td class="jp-num">{statut}</td>'
                            f'<td style="text-align:right">{action}</td></tr>')
                cards.append(f'<div style="border-top:1px solid #232a38;padding:10px 0;{"" if r["actif"] else "opacity:.55"}">'
                             f'<div style="display:flex;justify-content:space-between;gap:8px"><b>{esc(r["offre"])}</b>'
                             f'<b style="color:{col};white-space:nowrap">{r["score"]:.0f} %</b></div><div class="jp-sub" '
                             f'style="margin:3px 0 6px"> {esc(r["entreprise"])} ·  {esc(r["ville"])} · {esc(r["contrat"])}'
                             f'<br> {sal} · via {esc(r["source"])}</div><div style="margin-bottom:8px">{statut}</div>'
                             f'{action}</div>')
            md(f"""<div class="jp-desk"><table class="jp-tbl"><tr><th>Offre</th><th>Salaire annuel</th><th>Score</th><th>Statut</th><th></th></tr>{''.join(rows)}</table></div>
<div class="jp-mob">{''.join(cards)}</div>""")
        

    # compétences et choix
    en_ligne = F[F["actif"]] if len(F) else F
    if len(en_ligne):
        b1, b2 = st.columns([1.55, 1], gap="medium")
        with b1:
            if not ss["profil"]:
                corps = ('<div class="jp-sub" style="margin-top:10px">Renseigne tes compétences dans « Mon Profil Matcher » '
                         'pour voir celles que tu as déjà et celles à travailler.</div>')
            else:
                cnt = Counter(s for c in en_ligne["competences"] for s in c)
                n = len(en_ligne)
                have = [(s, c) for s, c in cnt.most_common() if s in ss["profil"]][:6]
                todo = [(s, c) for s, c in cnt.most_common() if s not in ss["profil"]][:6]
                rendu = lambda items, colr: (barres([(s, c, colr, f"{c}/{n}", "") for s, c in items], n) if items
                                             else '<div class="jp-sub">—</div>')
                corps = f"""<div style="display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:8px">
<div><div style="color:{GREEN};font-weight:700">✓ Tu les as déjà</div>{rendu(have, GREEN)}</div>
<div><div style="color:{VIOLET};font-weight:700">→ À travailler en priorité</div>{rendu(todo, VIOLET)}</div></div>"""
            carte(f"""<div class="jp-h">Ce que demandent tes favoris</div>
<div class="jp-sub">Nombre de favoris encore en ligne qui citent chaque compétence</div>{corps}""")
        with b2:
            el = en_ligne.copy()
            el["milieu"] = el.apply(lambda r: pd.Series([r["smin"], r["smax"]], dtype=float).max(), axis=1)
            el["manque"] = el["competences"].apply(lambda c: len([s for s in c if s not in ss["profil"]]))
            best = el.sort_values("score", ascending=False).iloc[0]
            payes = el.dropna(subset=["milieu"])
            paid = payes.sort_values("milieu", ascending=False).iloc[0] if len(payes) else None
            autres = el[~el["offer_id"].isin([best["offer_id"]] + ([paid["offer_id"]] if paid is not None else []))]
            easy = (autres if len(autres) else el).sort_values(["manque", "score"], ascending=[True, False]).iloc[0]

            def pick(lab, r, extra):
                return (f'<div class="jp-pick"><span class="jp-sub" style="font-size:.76rem">{lab}</span><br>'
                        f'<b>{esc(r["offre"])}</b> <span class="jp-sub">· {esc(r["entreprise"])}</span><br>'
                        f'<span style="font-size:.84rem;color:#c9d3df">{extra}</span></div>')
            k = int(easy["manque"])
            html_pick = pick("MEILLEURE CORRESPONDANCE", best, f"score {best['score']:.0f} %")
            html_pick += (pick("MEILLEUR SALAIRE", paid, salaire_txt(paid["smin"], paid["smax"]) + " / an")
                          if paid is not None else "")
            if ss["profil"] and easy["competences"] and len(autres):
                html_pick += pick("LA PLUS ACCESSIBLE", easy,
                                  "tu as déjà toutes les compétences demandées" if k == 0
                                  else "une seule compétence à acquérir" if k == 1 else f"{k} compétences à acquérir")
            carte(f"""<div class="jp-h"> Par laquelle commencer ?</div>
<div class="jp-sub" style="margin-bottom:8px">Calculé sur tes favoris encore en ligne</div>{html_pick}""")