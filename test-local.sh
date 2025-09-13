#!/bin/bash

echo "🧪 TEST LOCAL - Agent avec close_on_disconnect=False"
echo "=================================================="

# Fonction de nettoyage
cleanup() {
    echo ""
    echo "🛑 Arrêt des services..."
    
    # Tuer le serveur LiveKit local
    if [ ! -z "$LIVEKIT_PID" ]; then
        echo "⏹️  Arrêt du serveur LiveKit (PID: $LIVEKIT_PID)..."
        kill $LIVEKIT_PID 2>/dev/null
    fi
    
    # Restaurer la config
    cd next-voice-labs-demo/agent-python
    if [ -f .env.backup ]; then
        cp .env.backup .env
        echo "✅ Configuration restaurée"
    fi
    
    echo "🏁 Test terminé"
    exit 0
}

# Configurer le signal handler
trap cleanup INT TERM

echo "🚀 1. Démarrage du serveur LiveKit local..."
livekit-server --dev --bind 0.0.0.0 --port 7880 &
LIVEKIT_PID=$!
echo "📡 Serveur LiveKit démarré (PID: $LIVEKIT_PID) sur localhost:7880"

echo "⏳ Attente du démarrage du serveur..."
sleep 3

cd next-voice-labs-demo/agent-python

echo "🔄 2. Configuration .env.local (serveur local)..."
cp .env .env.backup
cp .env.local .env

echo "✅ Configuration switchée vers serveur LOCAL"
echo "🔧 Correction appliquée: close_on_disconnect=False"
echo ""
echo "🎯 3. Démarre l'agent en mode console..."
echo "📝 Tu peux maintenant taper et l'agent devrait répondre"
echo "⚡ Test: écris quelque chose et appuie sur Entrée"
echo "🚫 CTRL+C pour arrêter"
echo ""

python agent_3models_local_only.py console

cleanup