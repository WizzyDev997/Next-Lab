#!/bin/bash

# Configuration du monitoring et alertes pour next-voice-labs-agent
RESOURCE_GROUP="Next-Voice-Labs-demo"
CONTAINER_APP_NAME="next-voice-labs-agent"
SUBSCRIPTION_ID="ff0b9ee0-071c-4dbc-a165-e339fb3674a7"

echo "🔍 Configuration du monitoring pour ${CONTAINER_APP_NAME}..."

# 1. Créer un groupe d'actions pour les alertes
echo "📧 Création du groupe d'actions..."
az monitor action-group create \
  --resource-group $RESOURCE_GROUP \
  --name "container-alerts" \
  --short-name "container" \
  --action email alert-admin abdonline09@gmail.com

# 2. Alerte pour les crashs/redémarrages
echo "🚨 Configuration alerte crashs..."
az monitor metrics alert create \
  --name "container-restart-alert" \
  --resource-group $RESOURCE_GROUP \
  --scopes "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.App/containerApps/${CONTAINER_APP_NAME}" \
  --condition "count 'Restarts' > 2" \
  --evaluation-frequency 1m \
  --window-size 5m \
  --severity 2 \
  --action-group "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/microsoft.insights/actionGroups/container-alerts"

# 3. Alerte pour l'usage CPU élevé
echo "🔥 Configuration alerte CPU..."
az monitor metrics alert create \
  --name "container-cpu-alert" \
  --resource-group $RESOURCE_GROUP \
  --scopes "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.App/containerApps/${CONTAINER_APP_NAME}" \
  --condition "avg 'UsageNanoCores' > 1500000000" \
  --evaluation-frequency 1m \
  --window-size 5m \
  --severity 3 \
  --action-group "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/microsoft.insights/actionGroups/container-alerts"

# 4. Alerte pour l'usage mémoire élevé
echo "💾 Configuration alerte mémoire..."
az monitor metrics alert create \
  --name "container-memory-alert" \
  --resource-group $RESOURCE_GROUP \
  --scopes "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.App/containerApps/${CONTAINER_APP_NAME}" \
  --condition "avg 'WorkingSetBytes' > 3221225472" \
  --evaluation-frequency 1m \
  --window-size 5m \
  --severity 3 \
  --action-group "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/microsoft.insights/actionGroups/container-alerts"

# 5. Alerte pour les réplicas en état unhealthy
echo "🏥 Configuration alerte santé..."
az monitor metrics alert create \
  --name "container-health-alert" \
  --resource-group $RESOURCE_GROUP \
  --scopes "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.App/containerApps/${CONTAINER_APP_NAME}" \
  --condition "avg 'Replicas' < 1" \
  --evaluation-frequency 1m \
  --window-size 3m \
  --severity 1 \
  --action-group "/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}/providers/microsoft.insights/actionGroups/container-alerts"

echo "✅ Monitoring configuré avec succès !"
echo "📊 Les métriques sont disponibles dans Azure Monitor"
echo "📧 Les alertes seront envoyées à abdonline09@gmail.com"