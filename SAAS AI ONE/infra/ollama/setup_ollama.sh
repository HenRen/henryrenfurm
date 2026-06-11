#!/usr/bin/env bash
# WBS 1A.1.3 — Ollama installeren op Ubuntu 22.04 LTS
# Uitvoeren als root of met sudo op de klant-server / VPS
# Vereisten: Ubuntu 22.04 LTS, 16GB+ RAM, 50GB+ schijf
set -euo pipefail

OLLAMA_SERVICE_USER="ollama"
BACKEND_IP="${BACKEND_IP:-}"  # Stel in via env: BACKEND_IP=10.0.0.5 ./setup_ollama.sh

echo "=== AI ONE — Ollama installatie ==="

# 1. Ollama installeren via officieel script
if ! command -v ollama &>/dev/null; then
    echo "[1/5] Ollama downloaden en installeren..."
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "[1/5] Ollama al geïnstalleerd — versie: $(ollama --version)"
fi

# 2. Systemd-service kopiëren (WBS 1A.1.4)
echo "[2/5] Systemd-service configureren..."
cp "$(dirname "$0")/ollama.service" /etc/systemd/system/ollama.service
systemctl daemon-reload
systemctl enable ollama
systemctl restart ollama
sleep 2
systemctl is-active --quiet ollama && echo "    ✓ ollama.service actief" || { echo "    ✗ Service start mislukt"; exit 1; }

# 3. Firewall (WBS 1A.1.5)
echo "[3/5] Firewall configureren..."
if command -v ufw &>/dev/null; then
    ufw --force enable
    # Blokkeer publieke toegang op 11434
    ufw deny 11434/tcp comment "Ollama — publiek geblokkeerd"
    if [[ -n "$BACKEND_IP" ]]; then
        ufw allow from "$BACKEND_IP" to any port 11434 proto tcp comment "Ollama — backend toegang"
        echo "    ✓ Toegang toegestaan vanuit $BACKEND_IP"
    else
        echo "    ⚠ BACKEND_IP niet ingesteld — poort 11434 volledig geblokkeerd"
        echo "      Stel BACKEND_IP in en voer uit: ufw allow from <IP> to any port 11434"
    fi
else
    echo "    ⚠ ufw niet beschikbaar — handmatige firewall-configuratie vereist"
fi

# 4. Modellen downloaden (WBS 1A.2.1–1A.2.3)
echo "[4/5] Modellen downloaden..."
echo "    → llama3.2:8b (primair)"
ollama pull llama3.2:8b
echo "    → nomic-embed-text (embeddings)"
ollama pull nomic-embed-text
echo "    → mistral:7b (backup)"
ollama pull mistral:7b

# 5. Custom Modelfile registreren (WBS 1A.2.5)
echo "[5/5] Custom model 'klant-assistent' registreren..."
MODELFILE_PATH="$(dirname "$0")/Modelfile"
if [[ -f "$MODELFILE_PATH" ]]; then
    ollama create klant-assistent -f "$MODELFILE_PATH"
    echo "    ✓ klant-assistent model aangemaakt"
else
    echo "    ⚠ Modelfile niet gevonden op $MODELFILE_PATH"
fi

echo ""
echo "=== Installatie voltooid ==="
echo "Beschikbare modellen:"
ollama list
echo ""
echo "Health-check: curl http://localhost:11434/api/version"
