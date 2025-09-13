#!/usr/bin/env python3
"""
Debug Twilio - Test authentification directe
"""
import os
from dotenv import load_dotenv
from pathlib import Path
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException

# Charger les variables d'environnement
load_dotenv(dotenv_path=Path(__file__).parent / '.env')

def debug_twilio():
    """Debug complet Twilio"""
    try:
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        twilio_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        print("🔍 Debug Twilio Authentification")
        print(f"Account SID: {account_sid}")
        print(f"Phone Number: {twilio_phone}")
        print(f"Auth Token: {auth_token[:10]}..." if auth_token else "Missing")
        
        # Créer le client
        client = Client(account_sid, auth_token)
        
        print("\n1. Test authentification basique...")
        
        # Test 1: Récupérer les infos du compte
        try:
            account = client.api.accounts(account_sid).fetch()
            print(f"✅ Compte Twilio valide: {account.friendly_name}")
            print(f"   Status: {account.status}")
            print(f"   Type: {account.type}")
        except Exception as e:
            print(f"❌ Erreur récupération compte: {e}")
            return False
        
        print("\n2. Test liste des numéros de téléphone...")
        
        # Test 2: Lister les numéros disponibles
        try:
            numbers = client.incoming_phone_numbers.list(limit=5)
            print(f"✅ {len(numbers)} numéro(s) trouvé(s):")
            for number in numbers:
                print(f"   - {number.phone_number} ({number.friendly_name})")
        except Exception as e:
            print(f"❌ Erreur liste numéros: {e}")
        
        print("\n3. Test envoi SMS réel...")
        
        # Test 3: Tentative d'envoi SMS avec gestion d'erreur détaillée
        try:
            message = client.messages.create(
                body="Test SMS depuis Next Voice Labs! 🏥",
                from_=twilio_phone,
                to="+41764528399"  # Remplacez par votre numéro
            )
            print(f"✅ SMS envoyé avec succès: {message.sid}")
            print(f"   Status: {message.status}")
            print(f"   Direction: {message.direction}")
            return True
            
        except TwilioRestException as e:
            print(f"❌ Erreur Twilio spécifique:")
            print(f"   Code d'erreur: {e.code}")
            print(f"   Message: {e.msg}")
            print(f"   Status: {e.status}")
            print(f"   URI: {e.uri}")
            
            if e.code == 20003:
                print("🔧 Problème d'authentification - vérifiez vos credentials")
            elif e.code == 21211:
                print("🔧 Numéro de téléphone invalide")
            elif e.code == 21608:
                print("🔧 Numéro expéditeur non vérifié")
                
            return False
            
        except Exception as e:
            print(f"❌ Erreur générale: {e}")
            return False
        
    except Exception as e:
        print(f"❌ Erreur critique: {e}")
        return False

if __name__ == "__main__":
    success = debug_twilio()
    print(f"\n{'✅' if success else '❌'} Debug Twilio {'réussi' if success else 'échoué'}")