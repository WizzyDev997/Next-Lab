"""
Script de test pour vérifier l'intégration dashboard
"""

import asyncio
import sys
from dashboard_integration import dashboard_integration

async def test_dashboard_integration():
    print("🧪 Test de l'intégration dashboard")
    print("=" * 50)
    
    # Test 1: Configuration
    print(f"📊 Dashboard URL: {dashboard_integration.dashboard_url}")
    
    # Test 2: Définir un ID de session
    test_session_id = "test-session-123"
    dashboard_integration.set_session_id(test_session_id)
    print(f"✅ Session ID définie: {dashboard_integration.session_id}")
    
    # Test 3: Notifier le début de session
    print("🟢 Test notification début de session...")
    await dashboard_integration.notify_session_start("test_room_456")
    
    # Test 4: Envoyer des données de conversation
    print("💬 Test envoi données de conversation...")
    
    test_conversation = [
        {
            "role": "assistant",
            "content": "Guten Tag! Ich bin Sarah, Ihre ambulante Assistentin an der Klinik Zürich.",
            "timestamp": "2025-08-23T23:30:00.000Z"
        },
        {
            "role": "user", 
            "content": "Hallo, ich habe Kopfschmerzen.",
            "timestamp": "2025-08-23T23:30:10.000Z"
        },
        {
            "role": "assistant",
            "content": "Das tut mir leid zu hören. Darf ich bitte Ihren Namen haben?",
            "timestamp": "2025-08-23T23:30:15.000Z"
        },
        {
            "role": "user",
            "content": "Ich bin Abdullah Ghazlani.",
            "timestamp": "2025-08-23T23:30:20.000Z"
        }
    ]
    
    test_summary = """- Datum: 23.08.2025
- Zeit: 23:30:00
- Patient: Abdullah Ghazlani
- Besuchsgrund: Kopfschmerzen
- Status: Test-Session
- Note: Données de test depuis Python"""
    
    success = await dashboard_integration.send_conversation_data(test_conversation, test_summary)
    
    if success:
        print("✅ Données de conversation envoyées avec succès!")
    else:
        print("❌ Erreur lors de l'envoi des données")
    
    # Test 5: Notifier la fin de session
    print("🔴 Test notification fin de session...")
    await dashboard_integration.notify_session_end()
    
    print("\n🎯 Test terminé!")
    print("Maintenant, allez sur http://localhost:3000/dashboard")
    print(f"et cherchez la session: {test_session_id}")

if __name__ == "__main__":
    print("Assurez-vous que le frontend NextJS tourne sur http://localhost:3000")
    print("Appuyez sur Entrée pour continuer...")
    input()
    
    asyncio.run(test_dashboard_integration())