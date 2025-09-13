#!/bin/bash
################################################################################
# Déploiement RAPIDE - Frontend uniquement avec nouvelles couleurs
################################################################################

set -e

# Configuration
RG="Next-Voice-Labs-demo"  
ACR="nextvoicelabsregistry"
FRONTEND_APP="next-voice-labs-frontend"

echo "🎨 DÉPLOIEMENT FRONTEND - Nouvelles couleurs"
echo "📦 Resource Group: $RG"
echo "📦 Container Registry: $ACR"
echo ""

# Vérifier si l'app frontend existe
echo "🔍 Vérification de l'app frontend existante..."
FRONTEND_EXISTS=$(az containerapp show --name $FRONTEND_APP --resource-group $RG --query "name" -o tsv 2>/dev/null || echo "none")

if [ "$FRONTEND_EXISTS" = "none" ]; then
    echo "❌ App frontend '$FRONTEND_APP' introuvable dans $RG"
    echo "📋 Apps disponibles :"
    az containerapp list --resource-group $RG --query "[].name" -o tsv
    echo ""
    echo "🔧 Utilise le bon nom d'app ou crée-la d'abord"
    exit 1
fi

# Se connecter au registre
echo "🔐 Connexion au registre Azure..."
az acr login --name $ACR

# Build du frontend avec nouvelles couleurs
echo "🎨 Build frontend avec nouvelles couleurs (Next=blanc, Lab=#c77dff)..."
cd next-voice-labs-demo/frontend

# Build avec tag daté
BUILD_TAG="colors-$(date +%Y%m%d-%H%M%S)"
docker build --platform linux/amd64 -t ${ACR}.azurecr.io/next-voice-labs-frontend:${BUILD_TAG} .
docker push ${ACR}.azurecr.io/next-voice-labs-frontend:${BUILD_TAG}

# Tag aussi comme latest
docker tag ${ACR}.azurecr.io/next-voice-labs-frontend:${BUILD_TAG} ${ACR}.azurecr.io/next-voice-labs-frontend:latest
docker push ${ACR}.azurecr.io/next-voice-labs-frontend:latest

cd ../..

echo "✅ Image frontend construite : ${BUILD_TAG}"

# Mise à jour de l'app
echo "🚀 Déploiement de la nouvelle image..."
az containerapp update \
  --name $FRONTEND_APP \
  --resource-group $RG \
  --image ${ACR}.azurecr.io/next-voice-labs-frontend:${BUILD_TAG}

echo "⏳ Attente du déploiement..."
sleep 10

# Vérification
STATUS=$(az containerapp show --name $FRONTEND_APP --resource-group $RG --query "properties.runningStatus" -o tsv)
URL=$(az containerapp show --name $FRONTEND_APP --resource-group $RG --query "properties.configuration.ingress.fqdn" -o tsv)

echo ""
if [ "$STATUS" = "Running" ]; then
    echo "🎉 SUCCÈS ! Frontend déployé avec nouvelles couleurs"
    echo "🌐 URL: https://$URL"
    echo ""
    echo "🎨 CHANGEMENTS APPLIQUÉS :"
    echo "• 'Next' → Blanc (text-white)"
    echo "• 'Lab' → Violet #c77dff"
    echo "• Icône voice → Violet #c77dff"
    echo ""
else
    echo "⚠️  Statut: $STATUS - Vérification des logs..."
    az containerapp logs show --name $FRONTEND_APP --resource-group $RG --tail 5
fi

echo "✅ Déploiement terminé!"