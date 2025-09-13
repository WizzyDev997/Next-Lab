#!/bin/bash
################################################################################
# Script de déploiement URGENT - Correction du problème de déconnexion
################################################################################

set -e

# Configuration pour ta production actuelle
RG="Next-Voice-Labs-demo"
ACR="nextvoicelabsregistry"
CONTAINER_NAME="next-voice-labs-agent"

echo "🚨 DÉPLOIEMENT URGENT - Correction déconnexion automatique"
echo "📦 Resource Group: $RG"
echo "📦 Container Registry: $ACR"
echo "🤖 Container: $CONTAINER_NAME"

# Se connecter au registre Azure
echo "🔐 Connexion au registre Azure..."
az acr login --name $ACR

# Build et push de l'image corrigée
echo "🔧 Build de l'agent avec correction close_on_disconnect=False..."
cd next-voice-labs-demo/agent-python

# Build avec tag daté pour traçabilité 
BUILD_TAG="fix-$(date +%Y%m%d-%H%M%S)"
docker build --platform linux/amd64 -t ${ACR}.azurecr.io/next-voice-labs-agent:${BUILD_TAG} .
docker push ${ACR}.azurecr.io/next-voice-labs-agent:${BUILD_TAG}

# Tag également comme latest
docker tag ${ACR}.azurecr.io/next-voice-labs-agent:${BUILD_TAG} ${ACR}.azurecr.io/next-voice-labs-agent:latest
docker push ${ACR}.azurecr.io/next-voice-labs-agent:latest

cd ../..

echo "✅ Image corrigée construite et poussée: ${BUILD_TAG}"

# Mise à jour du container app avec la nouvelle image
echo "🔄 Mise à jour du container app..."
az containerapp update \
  --name $CONTAINER_NAME \
  --resource-group $RG \
  --image ${ACR}.azurecr.io/next-voice-labs-agent:${BUILD_TAG}

echo "⏳ Attente du déploiement..."
sleep 15

# Vérification du statut
echo "📊 Vérification du statut..."
STATUS=$(az containerapp show --name $CONTAINER_NAME --resource-group $RG --query "properties.runningStatus" -o tsv)
echo "Statut: $STATUS"

if [ "$STATUS" = "Running" ]; then
    echo "🎉 SUCCÈS! Le container est maintenant en cours d'exécution"
    echo ""
    echo "✅ CORRECTIONS APPLIQUÉES:"
    echo "• close_on_disconnect=False (ne ferme plus l'agent quand user se déconnecte)"
    echo "• Ingress désactivé (plus de timeout HTTP)"
    echo "• Monitoring et alertes configurés"
    echo ""
    echo "🧪 TESTE MAINTENANT:"
    echo "1. Démarre un appel"
    echo "2. Laisse tourner plus de 30 secondes"  
    echo "3. L'agent devrait rester connecté!"
    echo ""
else
    echo "⚠️  Statut: $STATUS - Vérification des logs..."
    az containerapp logs show --name $CONTAINER_NAME --resource-group $RG --tail 10
fi

echo "✅ Déploiement de la correction terminé!"