# 🎯 Dashboard Setup & Test Guide

## Étapes pour voir des données réelles dans le dashboard

### 1. ✅ **Vérifier la configuration LiveKit**

Testez d'abord la connection LiveKit :
```bash
curl http://localhost:3000/api/test-livekit
```

### 2. 🚀 **Démarrer les services**

```bash
# Terminal 1 - Frontend NextJS
cd /Users/abd/agents-playground/Tavus/docker-deploy/frontend
npm run dev

# Terminal 2 - Agent Python (installer les dépendances d'abord)
cd /Users/abd/agents-playground/Tavus/docker-deploy/agent-python
pip install -r requirements.txt
python agent_3models_local_only.py

# Terminal 3 - LiveKit Server (si local)
cd /Users/abd/agents-playground/Tavus/docker-deploy
./start-local-livekit.sh
```

### 3. 📊 **Tester les APIs du dashboard**

```bash
# Test de base
curl http://localhost:3000/api/livekit/sessions

# Test détaillé 
curl http://localhost:3000/api/livekit/sessions/test-session-id

# Test des webhooks
curl -X POST http://localhost:3000/api/setup-webhooks -d '{"action":"test"}'
```

### 4. 🎤 **Générer des données avec une session vocale**

1. **Allez sur** : `http://localhost:3000`
2. **Cliquez** : "Start Call"  
3. **Parlez avec Sarah** : Dites votre nom, symptômes, etc.
4. **Terminez l'appel**
5. **Allez sur** : `http://localhost:3000/dashboard`

### 5. 📈 **Vérifier les données dans le dashboard**

Le dashboard devrait maintenant montrer :
- **Statistiques** : Nombre d'appels, durée totale
- **Liste des sessions** : Avec vos sessions récentes
- **Bouton "Détails"** : Pour voir transcription + résumé
- **Données temps réel** : Depuis LiveKit + votre agent

### 6. 🐛 **Debug si pas de données**

#### Vérifiez les logs :

```bash
# Frontend NextJS
# Les logs apparaissent dans le terminal où vous avez lancé npm run dev

# Agent Python  
# Les logs apparaissent dans le terminal où vous avez lancé l'agent
# Cherchez : "✅ Dashboard:" et "📊 Dashboard:"

# LiveKit (si local)
# Vérifiez que le serveur LiveKit tourne sur localhost:7880
```

#### Testez manuellement l'agent :

```bash
# Envoi manuel de données de test
curl -X POST http://localhost:3000/api/agent/conversation/test-session \
  -H "Content-Type: application/json" \
  -d '{
    "sessionId": "test-session",
    "messages": [
      {
        "id": "1",
        "timestamp": "'$(date -Iseconds)'",
        "speaker": "agent", 
        "speakerName": "Sarah",
        "content": "Guten Tag! Ich bin Sarah.",
        "duration": 3.0,
        "confidence": 0.98
      }
    ],
    "summary": {"patientName": "Test Patient"},
    "metadata": {"messageCount": 1}
  }'
```

### 7. 🎯 **Configuration webhooks LiveKit Cloud**

Si vous utilisez LiveKit Cloud :

1. **Allez sur** : https://cloud.livekit.io/dashboard
2. **Settings > Webhooks**  
3. **Ajoutez l'URL** : `https://votre-domaine.com/api/livekit/webhooks`
4. **Sélectionnez** : `room_started`, `room_finished`, `participant_joined`, `participant_left`

### 8. 📱 **URLs importantes**

- **Dashboard** : http://localhost:3000/dashboard
- **API Test** : http://localhost:3000/api/test-livekit  
- **Sessions API** : http://localhost:3000/api/livekit/sessions
- **Webhook Setup** : http://localhost:3000/api/setup-webhooks

### 9. ⚡ **Prochaines améliorations**

- [ ] Base de données pour persistance des données
- [ ] Enregistrements audio MP3 réels  
- [ ] Intégration LiveKit Analytics API
- [ ] Notifications temps réel via WebSockets
- [ ] Export des données en PDF/CSV

## 🎉 Résultat attendu

Après avoir suivi ces étapes, votre dashboard devrait afficher :
- **Vraies sessions** depuis LiveKit
- **Transcriptions** de vos conversations avec Sarah
- **Résumés médicaux** automatiques  
- **Statistiques** calculées en temps réel
- **Interface interactive** avec boutons fonctionnels

Si vous voyez encore des données fictives, vérifiez que l'agent Python envoie bien les données vers `http://localhost:3000/api/agent/conversation/[sessionId]`.