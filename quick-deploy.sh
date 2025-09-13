#!/bin/bash
################################################################################
# Déploiement EXPRESS - Met à jour seulement la config existante
################################################################################

echo "⚡ DÉPLOIEMENT EXPRESS - Redémarrage des apps"
echo "============================================="

RG="Next-Voice-Labs-demo"

# Redémarrer les apps pour appliquer les corrections
echo "🔄 Redémarrage de l'agent (avec close_on_disconnect=False)..."
az containerapp revision restart --name next-voice-labs-agent --resource-group $RG

echo "🔄 Redémarrage du frontend..."
az containerapp revision restart --name next-voice-labs-frontend --resource-group $RG

echo "⏳ Attente du redémarrage..."
sleep 15

# Vérification des statuts
echo "📊 Vérification des statuts:"
echo ""

AGENT_STATUS=$(az containerapp show --name next-voice-labs-agent --resource-group $RG --query "properties.runningStatus" -o tsv)
FRONTEND_STATUS=$(az containerapp show --name next-voice-labs-frontend --resource-group $RG --query "properties.runningStatus" -o tsv)
FRONTEND_URL=$(az containerapp show --name next-voice-labs-frontend --resource-group $RG --query "properties.configuration.ingress.fqdn" -o tsv)

echo "🤖 Agent: $AGENT_STATUS"
echo "🌐 Frontend: $FRONTEND_STATUS"
echo ""

if [ "$FRONTEND_STATUS" = "Running" ] && [ "$AGENT_STATUS" = "Running" ]; then
    echo "🎉 SUCCÈS ! Les deux apps sont actives"
    echo "🌐 URL Frontend: https://$FRONTEND_URL"
    echo ""
    echo "✅ CORRECTIONS APPLIQUÉES:"
    echo "• Agent: close_on_disconnect=False (ne se ferme plus)"
    echo "• Ingress désactivé (plus de timeout HTTP)"
    echo "• Alertes configurées"
    echo ""
    echo "🧪 TESTE MAINTENANT:"
    echo "1. Va sur https://$FRONTEND_URL"
    echo "2. Démarre un appel" 
    echo "3. L'agent devrait rester connecté plus de 30 secondes!"
    echo ""
else
    echo "⚠️  Problème détecté, vérification des logs..."
    if [ "$AGENT_STATUS" != "Running" ]; then
        echo "Agent logs:"
        az containerapp logs show --name next-voice-labs-agent --resource-group $RG --tail 5
    fi
    if [ "$FRONTEND_STATUS" != "Running" ]; then
        echo "Frontend logs:"
        az containerapp logs show --name next-voice-labs-frontend --resource-group $RG --tail 5
    fi
fi

echo "✅ Déploiement express terminé!"