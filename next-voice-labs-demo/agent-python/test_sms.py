#!/usr/bin/env python3
"""
Test simple pour vérifier l'envoi SMS Twilio
"""
import os
from dotenv import load_dotenv
from pathlib import Path
from twilio.rest import Client

# Charger les variables d'environnement
load_dotenv(dotenv_path=Path(__file__).parent / '.env')

def test_twilio_sms():
    """Test simple d'envoi SMS"""
    try:
        # Récupérer les credentials Twilio
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        twilio_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        print(f"📋 Configuration Twilio:")
        print(f"   Account SID: {'✅ Configuré' if account_sid else '❌ Manquant'}")
        print(f"   Auth Token: {'✅ Configuré' if auth_token else '❌ Manquant'}")
        print(f"   Phone Number: {twilio_phone if twilio_phone else '❌ Manquant'}")
        
        if not all([account_sid, auth_token, twilio_phone]):
            print("❌ Configuration Twilio incomplète")
            return False
        
        # Créer le client Twilio
        client = Client(account_sid, auth_token)
        print("✅ Client Twilio créé avec succès")
        
        # Numéro de test réel
        test_number = "+41764528399"
        
        # Message de test
        test_message = """🏥 Next Voice Labs - Test SMS

✅ Rendez-vous confirmé:
👤 Test Patient  
📅 12.09.2025 à 16:00
🩺 Consultation générale

📍 Praxis Next Voice Labs
ℹ️ Arrivez 15min en avance.

Merci!"""
        
        print(f"📱 Tentative d'envoi SMS RÉEL vers: {test_number}")
        print(f"📱 Depuis le numéro: {twilio_phone}")
        
        # Test d'authentification d'abord
        try:
            # Vérifier l'authentification en récupérant les infos du compte
            account = client.api.accounts(account_sid).fetch()
            print(f"✅ Authentification réussie - Compte: {account.friendly_name}")
            print(f"   Status du compte: {account.status}")
        except Exception as auth_error:
            print(f"❌ Erreur d'authentification: {auth_error}")
            return False
        
        # Envoyer le SMS réel
        try:
            message = client.messages.create(
                body=test_message,
                from_=twilio_phone,
                to=test_number
            )
            
            print(f"✅ SMS envoyé avec succès!")
            print(f"   Message SID: {message.sid}")
            print(f"   Status: {message.status}")
            print(f"   To: {message.to}")
            print(f"   From: {message.from_}")
            return True
            
        except Exception as sms_error:
            print(f"❌ Erreur envoi SMS: {sms_error}")
            print(f"   Type d'erreur: {type(sms_error).__name__}")
            if hasattr(sms_error, 'code'):
                print(f"   Code d'erreur: {sms_error.code}")
            if hasattr(sms_error, 'status'):
                print(f"   Status HTTP: {sms_error.status}")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur test SMS: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Test SMS Twilio - Next Voice Labs")
    success = test_twilio_sms()
    if success:
        print("✅ Test de configuration Twilio réussi")
    else:
        print("❌ Test de configuration Twilio échoué")