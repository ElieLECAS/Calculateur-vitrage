import streamlit as st
import pandas as pd
import json
import logging
import sys
import os
import traceback
from datetime import datetime

# Import optionnel de psutil pour le monitoring
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# Configuration du logging
log_dir = 'logs'
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, 'app.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Logger si psutil n'est pas disponible
if not PSUTIL_AVAILABLE:
    logger.warning("psutil non disponible - le monitoring des ressources sera désactivé")

# ===== GESTION D'ERREUR GLOBALE =====
# Cette fonction capture TOUTES les exceptions non gérées par les try/except
def gestionnaire_exception_globale(exc_type, exc_value, exc_traceback):
    """Capture toutes les exceptions non gérées."""
    if issubclass(exc_type, KeyboardInterrupt):
        # Ne pas logger les interruptions clavier
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    
    logger.critical(
        "=" * 70,
        exc_info=(exc_type, exc_value, exc_traceback)
    )
    logger.critical(f"EXCEPTION NON GÉRÉE: {exc_type.__name__}: {exc_value}")
    logger.critical(f"Traceback complet:\n{''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))}")
    logger.critical("=" * 70)
    
    # Tenter une récupération automatique si Streamlit est disponible
    try:
        # Vérifier si st.set_page_config a été appelé (session_state disponible)
        try:
            # Initialiser session_state si nécessaire
            if 'recovery_attempts' not in st.session_state:
                st.session_state.recovery_attempts = 0
                st.session_state.last_error = None
                st.session_state.max_recovery_attempts = 3
            
            st.session_state.last_error = f"{exc_type.__name__}: {exc_value}"
            st.session_state.recovery_attempts += 1
            
            if st.session_state.recovery_attempts < st.session_state.max_recovery_attempts:
                logger.info(f"Tentative de récupération automatique {st.session_state.recovery_attempts}/{st.session_state.max_recovery_attempts}")
                st.error(f"❌ **Erreur critique**: {exc_type.__name__}: {exc_value}")
                st.warning("🔄 Tentative de récupération automatique...")
                import time
                time.sleep(1)
                st.rerun()
            else:
                st.error(f"❌ **Erreur critique non gérée**: {exc_type.__name__}: {exc_value}")
                st.error("Maximum de tentatives de récupération atteint. Veuillez recharger la page manuellement.")
        except AttributeError:
            # session_state n'est pas disponible (st.set_page_config pas encore appelé)
            logger.warning("session_state non disponible, impossible de récupérer automatiquement")
    except:
        # Si Streamlit n'est pas disponible, on ne peut rien faire
        pass
    
    # Appeler le gestionnaire par défaut pour le comportement standard
    sys.__excepthook__(exc_type, exc_value, exc_traceback)

# Installer le gestionnaire d'exception global
sys.excepthook = gestionnaire_exception_globale

logger.info("=" * 50)
logger.info("DÉMARRAGE DE L'APPLICATION")
logger.info(f"Timestamp: {datetime.now()}")
logger.info("Gestionnaire d'exception globale installé")
logger.info("=" * 50)

# Configuration de la page (DOIT être appelé en premier)
try:
    st.set_page_config(
        page_title="Calculateur Vitrage DTU 39",
        page_icon="🪟",
        layout="wide"
    )
    logger.info("Configuration de la page Streamlit réussie")
except Exception as e:
    logger.error(f"Erreur lors de la configuration de la page: {e}", exc_info=True)
    raise

# ===== SYSTÈME DE RÉCUPÉRATION AUTOMATIQUE =====
# Initialiser le compteur de tentatives de récupération dans session_state
# (après st.set_page_config car session_state nécessite que la page soit configurée)
if 'recovery_attempts' not in st.session_state:
    st.session_state.recovery_attempts = 0
    st.session_state.last_error = None
    st.session_state.max_recovery_attempts = 3

def recuperer_erreur(erreur, contexte=""):
    """Gère une erreur et tente une récupération automatique."""
    # S'assurer que session_state est initialisé
    if 'recovery_attempts' not in st.session_state:
        st.session_state.recovery_attempts = 0
        st.session_state.last_error = None
        st.session_state.max_recovery_attempts = 3
    
    st.session_state.last_error = str(erreur)
    st.session_state.recovery_attempts += 1
    
    logger.error(f"Erreur détectée ({contexte}): {erreur}", exc_info=True)
    logger.info(f"Tentative de récupération {st.session_state.recovery_attempts}/{st.session_state.max_recovery_attempts}")
    
    # Si on n'a pas dépassé le maximum de tentatives, on relance
    if st.session_state.recovery_attempts < st.session_state.max_recovery_attempts:
        try:
            st.warning(f"⚠️ Une erreur s'est produite. Récupération automatique en cours... (tentative {st.session_state.recovery_attempts}/{st.session_state.max_recovery_attempts})")
            st.info("🔄 Rechargement de la page...")
            # Attendre un peu pour que l'utilisateur voie le message
            import time
            time.sleep(1)
            # Relancer l'app
            st.rerun()
        except Exception as e:
            logger.error(f"Impossible de relancer l'app: {e}", exc_info=True)
            st.error("❌ Impossible de récupérer automatiquement. Veuillez recharger la page manuellement.")
    else:
        # Trop de tentatives, on affiche l'erreur finale
        logger.error(f"Maximum de tentatives de récupération atteint ({st.session_state.max_recovery_attempts})")
        st.error("❌ **Erreur persistante** - Maximum de tentatives de récupération atteint.")
        st.error(f"Dernière erreur: {st.session_state.last_error}")
        st.error("Veuillez recharger la page manuellement ou consulter les logs.")
        
        # Bouton pour réinitialiser et réessayer
        if st.button("🔄 Réinitialiser et réessayer"):
            st.session_state.recovery_attempts = 0
            st.session_state.last_error = None
            st.rerun()

# Réinitialiser le compteur si l'app fonctionne correctement (après un certain temps sans erreur)
if st.session_state.recovery_attempts > 0:
    logger.info(f"Application récupérée après {st.session_state.recovery_attempts} tentative(s)")
    st.session_state.recovery_attempts = 0  # Réinitialiser pour la prochaine fois

# --- CHARGEMENT DES DÉPARTEMENTS ---
@st.cache_data
def charger_departements():
    """Charge les départements depuis le fichier JSON."""
    try:
        logger.info("Début du chargement des départements")
        with open("departements-francais.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.info(f"Fichier JSON chargé avec succès: {len(data)} départements")
        
        # Convertir en DataFrame
        df = pd.DataFrame(data)
        logger.info(f"DataFrame créé: {df.shape[0]} lignes, {df.shape[1]} colonnes")
        
        # Trier par numéro de département (déjà trié dans le JSON, mais on s'assure)
        df = df.sort_values('Département Numéro')
        logger.info("Tri des départements effectué avec succès")
        return df
    except FileNotFoundError as e:
        logger.error(f"Fichier departements-francais.json introuvable: {e}", exc_info=True)
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Erreur de décodage JSON: {e}", exc_info=True)
        raise
    except Exception as e:
        logger.error(f"Erreur lors du chargement des départements: {e}", exc_info=True)
        raise

# --- DONNÉES NUMÉRISÉES DU GRAPHIQUE (DTU 39 - 1250 Pa) ---
# Abaque DTU 39 - DV - pression 1250 Pa - Région 3, rugosité IIIb
# Format: "Nom du vitrage": [(Hauteur_mm, Largeur_Max_mm), ...]

abaques_1250 = {# COURBE BLEU FONCÉ (Pointillés courts)
    # Plateau court, chute très rapide dès le début.
    "4+4": [
        (1500, 1560), (1550, 1560), (1800, 1280), (2000, 1200),
        (2400, 1100), (2800, 1070), (3700, 1050)
    ],

    # COURBE MARRON (Pointillés)
    # Plateau jusqu'à ~1750, puis décroche.
    "33-2+4": [
        (1500, 1560), (1750, 1560), (2000, 1370),
        (2400, 1250), (2800, 1180), (3700, 1140)
    ],

    # COURBE ROUGE (Pointillés)
    # Plateau long jusqu'à ~2350.
    "6+4": [
        (1500, 1560), (2350, 1560), (2600, 1500),
        (3000, 1420), (3400, 1360), (3700, 1350)
    ],

    # COURBE BLEU CLAIR (Tirets longs)
    # Le plus résistant du plateau bas. Décroche vers 2450.
    "44-2+4": [
        (1500, 1560), (2450, 1560), (2800, 1480),
        (3200, 1420), (3700, 1370)
    ],

    # --- PLATEAU INTERMÉDIAIRE (Départ ~1800 mm) ---

    # COURBE VERTE (Pointillés) - (Ajouté car visible sur le graphe)
    # Chute immédiate comme le 4+4.
    "33-2+33-2": [
        (1500, 1800), (1800, 1800), (2000, 1550),
        (2400, 1380), (3000, 1300), (3700, 1250)
    ],

    # COURBE ROSE (Pointillés)
    # Plateau jusqu'à ~2250.
    "33-2+6": [
        (1500, 1800), (2250, 1800), (2500, 1650),
        (3000, 1550), (3700, 1450)
    ],

    # --- PLATEAU SUPÉRIEUR (Haute performance) ---

    # COURBE JAUNE (Trait plein) - 6+6
    # Limité par fabrication à 2190mm, puis courbe structurelle (sous les 5m²).
    "6+6": [
        (1500, 2190), (2200, 2190), (2400, 2030),
        (2800, 1750), (3200, 1550), (3700, 1400)
    ],

    # COURBE VERTE (Trait plein/mixte) - 44-2+6
    # Limité par fabrication à 2190mm, puis suit la courbe noire 5m².
    # (Formule: L = 5 000 000 / H)
    "44-2+6": [
        (1500, 2190), (2280, 2190), (2500, 2000),
        (3000, 1666), (3400, 1470), (3700, 1350)
    ],

    # COURBE ROUGE (Trait plein en haut) - 44-2+44-2
    # Limité par fabrication à 2230mm, puis suit la courbe noire 5m².
    "44-2+44-2": [
        (1500, 2230), (2240, 2230), (2500, 2000),
        (3000, 1666), (3400, 1470), (3700, 1350)
    ]
}
# --- DONNÉES NUMÉRISÉES DU GRAPHIQUE (DTU 39 - 900 Pa) ---
# Abaque DTU 39 - DV - pression 900 Pa - Région 1, rugosité IIIb
# Format: "Nom du vitrage": [(Hauteur_mm, Largeur_Max_mm), ...]
abaques_900 = {
    "4+4": [
        (1500, 1740), (1750, 1740), (2000, 1450), 
        (2400, 1320), (2800, 1250), (3200, 1220), (3700, 1190)
    ],

    # COURBE ORANGE (Légende: 33-2+4)
    # Plateau à ~1740, chute vers 1950
    "33-2+4": [
        (1500, 1740), (1950, 1740), (2200, 1550), 
        (2500, 1430), (2800, 1380), (3200, 1330), (3700, 1290)
    ],

    # COURBE ROUGE (Légende: 6+4)
    # Plateau à ~1740, chute vers 2700
    "6+4": [
        (1500, 1740), (2700, 1740), (2900, 1680),
        (3200, 1600), (3400, 1550), (3700, 1500)
    ],

    # COURBE BLEU CLAIR (Légende: 44-2+4)
    # Plateau à ~1740, chute vers 2750/2800 (légèrement au-dessus de la rouge)
    "44-2+4": [
        (1500, 1740), (2750, 1740), (3000, 1700),
        (3300, 1620), (3700, 1550)
    ],

    # COURBE VERTE (Légende: 33-2+33-2 / Texte Jaune: 6+6)
    # Plateau à ~1950, chute vers 1950/2000
    # Note: J'associe "6+6" à cette courbe car le texte jaune est proche
    "33-2+33-2": [
        (1500, 1950), (1950, 1950), (2200, 1750),
        (2500, 1600), (3000, 1480), (3700, 1400)
    ],

    # COURBE ROSE (Légende: 33-2+6)
    # Plateau à ~1950, chute vers 2500
    "33-2+6": [
        (1500, 1950), (2500, 1950), (2800, 1850),
        (3200, 1700), (3700, 1600)
    ],

    # ZONE SUPÉRIEURE (Texte Vert: 44-2+6)
    # Limitée par la ligne Jaune (2250) et la courbe Noire (5m²)
    # Formule courbe noire : Largeur = 5 000 000 / Hauteur
    "6+6": [
        (1500, 2250), (2200, 2250), (2500, 2000),
        (2800, 1785), (3200, 1560), (3700, 1350)
    ],
    "44-2+6": [
        (1500, 2250), (2200, 2250), (2500, 2000),
        (2800, 1785), (3200, 1560), (3700, 1350)
    ],

    # ZONE MAXIMALE (Texte Rouge: 44-2+44-2)
    # Idem, limitée par ligne Jaune et courbe Noire
    "44-2+44-2": [
        (1500, 2250), (2200, 2250), (2500, 2000),
        (2800, 1785), (3200, 1560), (3700, 1350)
    ]
}

def interpoler_limite(hauteur_demandee, points_courbe):
    """Calcule la largeur max autorisée pour une hauteur donnée via interpolation linéaire."""
    try:
        logger.debug(f"Interpolation pour hauteur={hauteur_demandee}, points={len(points_courbe)}")
        
        # Si hauteur en dessous du min de la courbe, on prend le plateau max
        if hauteur_demandee < points_courbe[0][0]:
            result = points_courbe[0][1]
            logger.debug(f"Hauteur en dessous du min, retour plateau max: {result}")
            return result
        
        # Si hauteur au dessus du max de la courbe, on s'arrête à la dernière valeur connue
        if hauteur_demandee > points_courbe[-1][0]:
            result = points_courbe[-1][1]
            logger.debug(f"Hauteur au dessus du max, retour dernière valeur: {result}")
            return result

        for i in range(len(points_courbe) - 1):
            h1, w1 = points_courbe[i]
            h2, w2 = points_courbe[i+1]
            
            if h1 <= hauteur_demandee <= h2:
                # Formule : y = y1 + (x - x1) * (y2 - y1) / (x2 - x1)
                limit = w1 + (hauteur_demandee - h1) * (w2 - w1) / (h2 - h1)
                logger.debug(f"Interpolation réussie entre [{h1},{w1}] et [{h2},{w2}]: {limit}")
                return limit
        
        logger.warning(f"Aucune interpolation trouvée pour hauteur={hauteur_demandee}")
        return 0
    except Exception as e:
        logger.error(f"Erreur dans interpoler_limite: {e}", exc_info=True)
        raise

def calculer(h, l, abaques):
    """Calcule la compatibilité des vitrages pour les dimensions données."""
    try:
        logger.info(f"Début du calcul pour dimensions: h={h}mm, l={l}mm")
        
        # Vérification Surface > 5m2
        surf = (h * l) / 1_000_000
        logger.info(f"Surface calculée: {surf:.2f} m²")
        
        if surf > 5.0:
            logger.warning(f"Surface dépasse 5 m²: {surf:.2f} m²")
            st.warning(f"⚠️ La surface ({surf:.2f} m²) dépasse 5 m². Merci de consulter le bureau d'études.")
            return None, surf
        
        # Vérification pour chaque vitrage
        resultats = []
        count_ok = 0
        
        logger.info(f"Vérification de {len(abaques)} types de vitrages")
        
        for nom_vitrage, points in abaques.items():
            try:
                # Vérifier l'orientation normale : hauteur = h, largeur = l
                limite_largeur_1 = interpoler_limite(h, points)
                compatible_1 = l <= (limite_largeur_1 + 0.1)
                
                # Vérifier l'orientation inversée : hauteur = l, largeur = h
                limite_largeur_2 = interpoler_limite(l, points)
                compatible_2 = h <= (limite_largeur_2 + 0.1)
                
                # Le vitrage est compatible si au moins une orientation fonctionne
                if compatible_1 or compatible_2:
                    statut = "COMPATIBLE"
                    count_ok += 1
                    # Afficher la limite de l'orientation qui fonctionne (ou la meilleure)
                    limite_affichee = limite_largeur_1 if compatible_1 else limite_largeur_2
                    logger.debug(f"Vitrage {nom_vitrage}: COMPATIBLE (limite={limite_affichee:.1f}mm)")
                else:
                    statut = "NON CONFORME"
                    # Afficher la meilleure limite (la plus grande)
                    limite_affichee = max(limite_largeur_1, limite_largeur_2)
                    logger.debug(f"Vitrage {nom_vitrage}: NON CONFORME (limite={limite_affichee:.1f}mm)")
                    
                resultats.append({
                    "Type de Vitrage": nom_vitrage,
                    "Statut": statut,
                    "Limite chartée (pour info)": f"{int(limite_affichee)} mm"
                })
            except Exception as e:
                logger.error(f"Erreur lors du traitement du vitrage {nom_vitrage}: {e}", exc_info=True)
                # Continuer avec les autres vitrages même en cas d'erreur
                resultats.append({
                    "Type de Vitrage": nom_vitrage,
                    "Statut": "ERREUR",
                    "Limite chartée (pour info)": "N/A"
                })
        
        logger.info(f"Calcul terminé: {count_ok}/{len(abaques)} vitrages compatibles")
        
        if count_ok == 0:
            logger.warning("Aucun vitrage standard ne correspond à ces dimensions")
            st.warning("⚠️ Aucun vitrage standard ne correspond à ces dimensions dans cet abaque.")
        
        return resultats, surf
    except Exception as e:
        logger.error(f"Erreur dans la fonction calculer: {e}", exc_info=True)
        raise

# --- INTERFACE STREAMLIT ---
try:
    st.title("🪟 Calculateur Vitrage DTU 39")
    logger.info("Titre de la page affiché")
except Exception as e:
    logger.error(f"Erreur lors de l'affichage du titre: {e}", exc_info=True)

# Chargement des départements
try:
    logger.info("Chargement des départements...")
    df_departements = charger_departements()
    logger.info("Départements chargés avec succès")
except Exception as e:
    logger.error(f"Erreur critique lors du chargement des départements: {e}", exc_info=True)
    recuperer_erreur(e, "chargement des départements")
    st.stop()

# Sélection du département
try:
    st.header("Sélection du département")
    logger.info("Affichage de la section sélection du département")
    
    # Créer une liste de départements au format "Numéro - Nom"
    departements_liste = [
        f"{int(row['Département Numéro'])} - {row['Département Nom']}"
        for _, row in df_departements.iterrows()
    ]
    logger.info(f"Liste de {len(departements_liste)} départements créée")

    departement_selectionne = st.selectbox(
        "Département",
        options=departements_liste,
        help="Sélectionnez votre département pour déterminer automatiquement la pression"
    )
    logger.info(f"Département sélectionné: {departement_selectionne}")

    # Extraire le numéro du département sélectionné
    numero_departement = int(departement_selectionne.split(" - ")[0])
    logger.debug(f"Numéro de département extrait: {numero_departement}")

    # Trouver la pression correspondante
    pression_departement = df_departements[
        df_departements['Département Numéro'] == numero_departement
   ]['Pression'].iloc[0]
    logger.info(f"Pression déterminée: {pression_departement} Pa")

    # Afficher la pression déterminée
    st.info(f"📊 Pression déterminée : **{int(pression_departement)} Pa**")

    # Détermination de l'abaque à utiliser selon la pression du département
    abaques_selectionnes = abaques_1250 if pression_departement == 1250 else abaques_900
    region = "Région 3" if pression_departement == 1250 else "Région 1"
    logger.info(f"Abaque sélectionné: {region}, {len(abaques_selectionnes)} types de vitrages")
except Exception as e:
    logger.error(f"Erreur dans la section sélection du département: {e}", exc_info=True)
    recuperer_erreur(e, "sélection du département")
    st.stop()

# Section Dimensions
try:
    st.header("Dimensions du chassis (mm)")
    logger.debug("Affichage de la section dimensions")
    
    col1, col2 = st.columns(2)

    with col1:
        hauteur = st.number_input("Dimension 1 (mm)", min_value=0.0, value=2000.0, step=10.0, format="%.0f")

    with col2:
        largeur = st.number_input("Dimension 2 (mm)", min_value=0.0, value=1500.0, step=10.0, format="%.0f")
    
    logger.debug(f"Dimensions saisies: hauteur={hauteur}mm, largeur={largeur}mm")

    if st.button("VÉRIFIER LES VITRAGES", type="primary", use_container_width=True):
        logger.info("Bouton VÉRIFIER LES VITRAGES cliqué")
        
        try:
            if hauteur <= 0 or largeur <= 0:
                logger.warning(f"Dimensions invalides: h={hauteur}, l={largeur}")
                st.error("❌ Veuillez entrer des dimensions numériques valides (ex: 2500).")
            else:
                # Vérifier que le ratio entre les dimensions ne dépasse pas 20
                ratio_max = max(hauteur, largeur) / min(hauteur, largeur)
                logger.debug(f"Ratio calculé: {ratio_max:.2f}")
                
                if ratio_max > 20:
                    logger.warning(f"Ratio trop élevé: {ratio_max:.1f}")
                    st.error(f"❌ Le ratio entre les dimensions ({ratio_max:.1f}) dépasse 20. Une dimension ne peut pas être plus de 20 fois supérieure à l'autre.")
                else:
                    logger.info("Lancement du calcul de compatibilité")
                    resultats, surface = calculer(hauteur, largeur, abaques_selectionnes)
                    
                    if resultats is not None:
                        logger.info("Affichage des résultats")
                        
                        # Affichage de la surface
                        st.info(f"📐 Surface calculée : **{surface:.2f} m²**")
                        
                        # Affichage des résultats dans un tableau avec style
                        st.header("Résultats de compatibilité")
                        df = pd.DataFrame(resultats)
                        logger.debug(f"DataFrame des résultats créé: {df.shape}")
                        
                        # Style du DataFrame avec couleurs
                        def colorer_statut(val):
                            if val == "COMPATIBLE":
                                return 'background-color: #d4edda; color: #155724'
                            else:
                                return 'background-color: #f8d7da; color: #721c24'
                        
                        styled_df = df.style.map(colorer_statut, subset=['Statut'])
                        st.dataframe(styled_df, width='stretch', hide_index=True)
                        logger.info("Résultats affichés avec succès")
                    else:
                        logger.info("Aucun résultat à afficher (surface > 5m²)")
        except Exception as e:
            logger.error(f"Erreur lors du traitement du bouton: {e}", exc_info=True)
            recuperer_erreur(e, "traitement du bouton de calcul")
except Exception as e:
    logger.error(f"Erreur dans la section dimensions: {e}", exc_info=True)
    recuperer_erreur(e, "section dimensions")

# Pied de page
try:
    st.markdown("---")
    st.caption(f"Basé sur DTU 39 - {region} - {int(pression_departement)} Pa - Ne remplace pas l'étude technique complète.")
    logger.debug("Pied de page affiché")
except Exception as e:
    logger.error(f"Erreur lors de l'affichage du pied de page: {e}", exc_info=True)

# ===== MONITORING DES RESSOURCES =====
def logger_ressources():
    """Log les ressources système (mémoire, CPU)."""
    if not PSUTIL_AVAILABLE:
        logger.debug("psutil non disponible pour le monitoring")
        return None, None
    
    try:
        process = psutil.Process(os.getpid())
        mem_info = process.memory_info()
        mem_mb = mem_info.rss / 1024 / 1024
        cpu_percent = process.cpu_percent(interval=0.1)
        
        logger.info(f"Ressources: Mémoire={mem_mb:.1f} MB, CPU={cpu_percent:.1f}%")
        
        # Alerte si mémoire élevée
        if mem_mb > 500:  # Plus de 500 MB
            logger.warning(f"⚠️ Utilisation mémoire élevée: {mem_mb:.1f} MB")
        
        return mem_mb, cpu_percent
    except Exception as e:
        logger.debug(f"Erreur lors du monitoring des ressources: {e}")
        return None, None

# Logger les ressources au démarrage
logger_ressources()

logger.info("Application chargée avec succès")

# ===== GESTION DES ERREURS STREAMLIT SPÉCIFIQUES =====
# Wrapper pour capturer les erreurs dans les callbacks Streamlit
def safe_streamlit_call(func, *args, **kwargs):
    """Exécute une fonction Streamlit de manière sécurisée."""
    try:
        return func(*args, **kwargs)
    except Exception as e:
        logger.error(f"Erreur dans l'appel Streamlit {func.__name__}: {e}", exc_info=True)
        st.error(f"❌ Erreur: {e}")
        return None

