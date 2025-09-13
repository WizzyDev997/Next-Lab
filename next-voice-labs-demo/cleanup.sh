#!/bin/bash
########################################################################################
# Script de nettoyage des anciennes ressources avant nouveau déploiement
########################################################################################

set -e

RG="rg-tavus-medical"

echo "🧹 Nettoyage des anciennes ressources dans $RG"
echo "=============================================="

# ----------------------------------------------------------
# 1. SUPPRIMER L'ANCIENNE CONTAINER APP MONOLITHIQUE
# ----------------------------------------------------------
echo "🗑️  1. Suppression de app-tavus-frontend (ancienne app monolithique)..."

az containerapp delete \
  --name app-tavus-frontend \
  --resource-group $RG \
  --yes || echo "⚠️ app-tavus-frontend n'existe pas ou déjà supprimée"

echo "✅ app-tavus-frontend supprimée"

# ----------------------------------------------------------  
# 2. SUPPRIMER L'ANCIENNE CONTAINER INSTANCE
# ----------------------------------------------------------
echo "🗑️  2. Suppression de tavus-medical-sarah-wss (ancienne container instance)..."

az container delete \
  --name tavus-medical-sarah-wss \
  --resource-group $RG \
  --yes || echo "⚠️ tavus-medical-sarah-wss n'existe pas ou déjà supprimée"

echo "✅ tavus-medical-sarah-wss supprimée"

# ----------------------------------------------------------
# 3. NETTOYER LE REGISTRE DOCKER (OPTIONNEL)
# ----------------------------------------------------------
echo "🧹 3. Nettoyage du registre Docker (suppression des anciennes images)..."

# Lister les repositories existants
echo "📋 Repositories actuels dans le registre:"
az acr repository list --name acrtavusmedical --output table || echo "Aucun repository trouvé"

# Supprimer l'ancien repository medical-agent s'il existe
az acr repository delete \
  --name acrtavusmedical \
  --repository medical-agent \
  --yes || echo "⚠️ Repository medical-agent n'existe pas"

echo "✅ Registre nettoyé"

# ----------------------------------------------------------
# 4. VÉRIFICATION DES RESSOURCES RESTANTES
# ----------------------------------------------------------
echo "📊 4. Vérification des ressources restantes..."

echo ""
echo "🔍 Ressources actuelles dans $RG:"
az resource list --resource-group $RG --output table

echo ""
echo "✅ NETTOYAGE TERMINÉ!"
echo "===================="
echo "🟢 CONSERVÉ:"
echo "  - acrtavusmedical (Container Registry)"
echo "  - env-tavus-medical (Container Apps Environment)"  
echo "  - workspace-xxx (Log Analytics)"
echo ""
echo "🔴 SUPPRIMÉ:"
echo "  - app-tavus-frontend (ancienne app monolithique)"
echo "  - tavus-medical-sarah-wss (ancienne container instance)"
echo "  - medical-agent (anciennes images Docker)"
echo ""
echo "🚀 Prêt pour le nouveau déploiement avec ./deploy.sh"