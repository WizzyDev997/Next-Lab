"""
Module d'intégration avec le dashboard NextJS
Envoie les données de conversation vers les APIs du dashboard
"""

import json
import aiohttp
import asyncio
from datetime import datetime
from typing import Dict, List, Any, Optional

class DashboardIntegration:
    def __init__(self, dashboard_url: str = "http://localhost:3000"):
        self.dashboard_url = dashboard_url
        self.session_id = None
        
    def set_session_id(self, session_id: str):
        """Définir l'ID de session actuel"""
        self.session_id = session_id
        print(f"📊 Dashboard: Session ID définie = {session_id}")
    
    async def send_conversation_data(self, conversation_history: List[Dict], summary: str = None):
        """Envoyer les données de conversation vers le dashboard"""
        if not self.session_id:
            print("⚠️ Dashboard: Pas de session ID définie, impossible d'envoyer les données")
            return False
            
        try:
            # Formatter les messages pour l'API
            messages = []
            for i, entry in enumerate(conversation_history):
                messages.append({
                    "id": str(i + 1),
                    "timestamp": entry.get("timestamp", datetime.now().isoformat()),
                    "speaker": "agent" if entry["role"] == "assistant" else "user", 
                    "speakerName": "Sarah" if entry["role"] == "assistant" else "Patient",
                    "content": entry["content"],
                    "duration": 3.0,  # Estimation
                    "confidence": 0.95
                })
            
            # Extraire les informations du résumé si disponible
            summary_data = {}
            if summary:
                # Parser le résumé pour extraire les informations structurées
                summary_data = self._parse_medical_summary(summary)
            
            conversation_data = {
                "sessionId": self.session_id,
                "startTime": messages[0]["timestamp"] if messages else datetime.now().isoformat(),
                "endTime": messages[-1]["timestamp"] if messages else datetime.now().isoformat(),
                "status": "completed",
                "messages": messages,
                "summary": summary_data,
                "metadata": {
                    "totalDuration": len(messages) * 15,  # Estimation 15s par message
                    "messageCount": len(messages),
                    "avgConfidence": 0.95,
                    "language": "de-CH",
                    "agentVersion": "3models_azure_v1.0"
                }
            }
            
            # Envoyer vers l'API
            url = f"{self.dashboard_url}/api/agent/conversation/{self.session_id}"
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=conversation_data) as response:
                    if response.status == 200:
                        result = await response.json()
                        print(f"✅ Dashboard: Données de conversation envoyées avec succès")
                        print(f"📊 Dashboard: {len(messages)} messages sauvegardés")
                        return True
                    else:
                        error_text = await response.text()
                        print(f"❌ Dashboard: Erreur {response.status}: {error_text}")
                        return False
                        
        except Exception as e:
            print(f"❌ Dashboard: Erreur lors de l'envoi des données: {e}")
            return False
    
    def _parse_medical_summary(self, summary: str) -> Dict[str, str]:
        """Parser le résumé médical pour extraire les informations structurées"""
        summary_data = {}
        
        try:
            lines = summary.split('\n')
            for line in lines:
                line = line.strip()
                if ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip('- ').strip()
                    value = value.strip()
                    
                    # Mapper les champs allemands vers les champs du dashboard
                    field_mapping = {
                        'Vollständiger Name': 'patientName',
                        'AHV-Nummer': 'ahvNumber', 
                        'Krankenversicherung': 'insurance',
                        'Grund der Konsultation': 'visitReason',
                        'Symptome': 'symptoms',
                        'Dauer der Symptome': 'symptomDuration',
                        'Status': 'status',
                        'Nächster Schritt': 'nextStep'
                    }
                    
                    mapped_key = field_mapping.get(key, key.lower().replace(' ', '_'))
                    summary_data[mapped_key] = value
                    
        except Exception as e:
            print(f"⚠️ Dashboard: Erreur parsing résumé: {e}")
            summary_data['raw_summary'] = summary
            
        return summary_data
    
    async def notify_session_start(self, room_name: str):
        """Notifier le début d'une session"""
        try:
            session_data = {
                "event": "session_started",
                "sessionId": self.session_id,
                "roomName": room_name,
                "timestamp": datetime.now().isoformat(),
                "agentVersion": "3models_azure_v1.0"
            }
            
            url = f"{self.dashboard_url}/api/agent/session-events"
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=session_data) as response:
                    if response.status == 200:
                        print(f"✅ Dashboard: Début de session notifié")
                    else:
                        print(f"⚠️ Dashboard: Erreur notification début de session: {response.status}")
                        
        except Exception as e:
            print(f"❌ Dashboard: Erreur notification session: {e}")
    
    async def notify_session_end(self):
        """Notifier la fin d'une session"""
        try:
            session_data = {
                "event": "session_ended", 
                "sessionId": self.session_id,
                "timestamp": datetime.now().isoformat()
            }
            
            url = f"{self.dashboard_url}/api/agent/session-events"
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=session_data) as response:
                    if response.status == 200:
                        print(f"✅ Dashboard: Fin de session notifiée")
                    else:
                        print(f"⚠️ Dashboard: Erreur notification fin de session: {response.status}")
                        
        except Exception as e:
            print(f"❌ Dashboard: Erreur notification fin session: {e}")

# Instance globale
dashboard_integration = DashboardIntegration()