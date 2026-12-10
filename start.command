#!/bin/bash
set -e

MODE="${1:-}"
URL_SITE="http://localhost:4200"

ROOT="/Users/pierre/Documents/F/UCL"
export PATH="/opt/homebrew/bin:$PATH"
export NG_CLI_ANALYTICS=false

cd "$ROOT"

if [ "$MODE" = "hors-ligne" ]; then
    # Mode hors ligne : pas de git pull, et le backend sert les caches prepares par
    # preparer_hors_ligne.py sans aucun appel reseau.
    export UCL_HORS_LIGNE=1
    URL_SITE="http://localhost:4200/championnats"
    echo "MODE HORS LIGNE : championnats Top 5 + 6-10 du weekend, donnees pre-chargees (aucune connexion necessaire)."
else
    echo "Recuperation des dernieres mises a jour (git pull)..."
    if ! git pull; then
        echo "Attention : la mise a jour Git a echoue (pas de connexion, modifications locales en conflit, etc.)."
        echo "Demarrage avec les fichiers actuels."
    fi
fi

# Libere les ports au cas ou un lancement precedent ne se serait pas arrete
# proprement (fermeture brutale du Terminal, veille, etc.).
for port in 8000 4200; do
    lsof -ti tcp:"$port" 2>/dev/null | xargs kill -TERM 2>/dev/null || true
done

echo "Demarrage du backend (FastAPI)..."
(cd "$ROOT" && "$ROOT/.venv/bin/python" -m uvicorn main:app --reload) &
BACKEND_PID=$!

echo "Demarrage du frontend (Angular)..."
(cd "$ROOT/ucl-app" && ./node_modules/.bin/ng serve) &
FRONTEND_PID=$!

CLEANED=0
cleanup() {
    [ "$CLEANED" = "1" ] && return
    CLEANED=1
    echo ""
    echo "Arret des serveurs..."
    # Tue les processus lances ainsi que leurs enfants (uvicorn --reload,
    # ng serve / esbuild, etc.).
    for pid in "$BACKEND_PID" "$FRONTEND_PID"; do
        pkill -TERM -P "$pid" 2>/dev/null || true
        kill -TERM "$pid" 2>/dev/null || true
    done
    # Filet de securite : libere les ports au cas ou des enfants survivraient.
    for port in 8000 4200; do
        lsof -ti tcp:"$port" 2>/dev/null | xargs kill -TERM 2>/dev/null || true
    done
    wait "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
    echo "Termine."
}
trap cleanup EXIT INT TERM HUP

echo "Attente que le frontend soit pret sur http://localhost:4200 ..."
until curl -s -o /dev/null "http://localhost:4200"; do
    sleep 2
done

echo ""
echo "  Site pret : http://localhost:4200"
echo "  Ctrl+C (ou fermer cette fenetre du Terminal) pour arreter les serveurs."
echo ""

# On ouvre le site dans Chrome (profil habituel). Fermer l'onglet n'arrete pas les serveurs.
if [ -d "/Applications/Google Chrome.app" ]; then
    if [ "$MODE" = "bet" ]; then
        # Deux fenetres Chrome : site a gauche (50%), Winamax a droite (50%)
        osascript <<'BET_EOF'
tell application "Finder" to set b to bounds of window of desktop
set sw to item 3 of b
set sh to item 4 of b
set halfW to sw div 2

tell application "Google Chrome"
    activate

    set w1 to make new window
    set URL of active tab of w1 to "http://localhost:4200"
    set bounds of w1 to {0, 25, halfW, sh}

    set w2 to make new window
    set URL of active tab of w2 to "https://www.winamax.fr/paris-sportifs"
    set bounds of w2 to {halfW, 25, sw, sh}
end tell
BET_EOF
    else
        open -a "Google Chrome" "$URL_SITE"
    fi

    # Les serveurs tournent jusqu'a ce que Pierre les arrete lui-meme
    # (Ctrl+C ou fermeture de la fenetre du Terminal) : fermer l'onglet ne coupe rien.
    wait
else
    echo "Google Chrome introuvable, ouverture dans le navigateur par defaut."
    open "http://localhost:4200"
    wait
fi