#!/bin/bash
# Installa Prism Launcher per Big Sur e le istanze ottimizzate.
# Uso di prova: PRISM_APPS=/cartella PRISM_DATA=/cartella ./Installa.command
cd "$(dirname "$0")" || exit 1
APPS="${PRISM_APPS:-/Applications}"
DATA="${PRISM_DATA:-$HOME/Library/Application Support/PrismLauncher}"
APP="Prism Launcher.app"
stop() { echo; echo "ERRORE: $1"; exit 1; }

echo "== Prism Launcher per Big Sur =="
[ -d "$APP" ] || stop "non trovo $APP: estrai tutto lo zip e riprova."
[ "$(sysctl -n hw.optional.avx2_0 2>/dev/null)" = "1" ] || stop "questa versione richiede un Mac Intel dal 2013 in poi."
pgrep -xq prismlauncher && stop "chiudi Prism Launcher e riprova."

if [ -e "$APPS/$APP" ]; then
    OLD="$APPS/Prism Launcher (vecchio $(date +%Y%m%d-%H%M%S)).app"
    mv "$APPS/$APP" "$OLD" || stop "non riesco a spostare la versione già presente."
    echo "La versione già presente è stata rinominata in: $OLD"
fi
ditto "$APP" "$APPS/$APP" || stop "non riesco a copiare l'app in $APPS."
echo "App installata in $APPS"

for src in Istanze/*/; do
    name="$(basename "$src")"
    dst="$DATA/instances/$name"
    if [ -e "$dst" ]; then
        echo "$name: esiste già, non la tocco."
        continue
    fi
    echo "$name: scarico i mod da Modrinth..."
    tmp="$DATA/instances/.tmp-$$"
    mkdir -p "$tmp" && ditto "$src" "$tmp" || stop "non riesco a scrivere in $DATA."
    mkdir -p "$tmp/.minecraft/mods"
    while read -r sha file url; do
        out="$tmp/.minecraft/mods/$file"
        if ! curl -fsSL --retry 3 -o "$out" "$url" || [ "$(shasum -a 512 "$out" | cut -d' ' -f1)" != "$sha" ]; then
            rm -rf "$tmp"
            stop "download di $file non riuscito. Controlla la connessione e riprova."
        fi
        echo "  ok $file"
    done < "$src/mods.txt"
    rm -f "$tmp/mods.txt"
    mv "$tmp" "$dst" || stop "non riesco a creare $dst."
done

echo
echo "Fatto! La prima volta: Applicazioni > tasto destro su Prism Launcher > Apri > Apri."
