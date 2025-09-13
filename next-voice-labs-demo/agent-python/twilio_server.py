#!/usr/bin/env python3
"""
Serveur MCP pour Twilio SMS - Next Voice Labs
Envoi de SMS de confirmation de rendez-vous médical
"""
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from pathlib import Path
import os
import logging
from datetime import datetime
from typing import Dict, Optional
from twilio.rest import Client
from twilio.base.exceptions import TwilioException

# Configuration du logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("twilio_server")

# Charger les variables d'environnement
load_dotenv(dotenv_path=Path(__file__).parent / '.env')

# Initialiser le serveur MCP
mcp = FastMCP("Next Voice Labs SMS")

def get_twilio_client():
    """
    Obtenir le client Twilio authentifié
    """
    try:
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        
        if not account_sid or not auth_token:
            raise Exception("❌ Variables Twilio manquantes: TWILIO_ACCOUNT_SID ou TWILIO_AUTH_TOKEN")
        
        client = Client(account_sid, auth_token)
        logger.info("✅ Client Twilio authentifié avec succès")
        return client
        
    except Exception as e:
        logger.error(f"❌ Erreur d'authentification Twilio: {e}")
        raise Exception(f"❌ Erreur d'authentification Twilio: {e}")

@mcp.tool()
def send_appointment_sms(patient_phone: str, patient_name: str, appointment_date: str, 
                        appointment_time: str, treatment_type: str = "Consultation", 
                        insurance: str = "", notes: str = "") -> Dict:
    """
    Envoyer un SMS de confirmation de rendez-vous au patient
    
    Args:
        patient_phone: Numéro de téléphone du patient (format: +41791234567)
        patient_name: Nom complet du patient
        appointment_date: Date du rendez-vous (format: "DD.MM.YYYY")
        appointment_time: Heure du rendez-vous (format: "HH:MM")
        treatment_type: Type de consultation (défaut: "Consultation")
        insurance: Nom de l'assurance du patient (optionnel)
        notes: Notes supplémentaires (optionnel)
    
    Returns:
        Dict avec le statut de l'envoi SMS
    """
    logger.info(f"📱 Tentative d'envoi SMS: {patient_phone} - RDV {appointment_date} {appointment_time}")
    
    try:
        client = get_twilio_client()
        twilio_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        if not twilio_phone:
            raise Exception("❌ TWILIO_PHONE_NUMBER non configuré")
        
        # Template SMS allemand de confirmation
        sms_body = f"""🏥 Next Voice Labs

✅ Termin bestätigt:

👤 {patient_name}
📅 {appointment_date} um {appointment_time}
🩺 {treatment_type}"""
        
        # Ajouter l'assurance si disponible
        if insurance:
            sms_body += f"\n🛡️ Versicherung: {insurance}"
        
        sms_body += f"""

📍 Adresse:
Nextvoicestrasse 9
3001 Bern

ℹ️ Bitte 15 Min. früher kommen.
Zum Absagen/Ändern: Bitte rufen Sie +41123456789 an.

Vielen Dank!"""
        
        # Ajouter les notes si disponibles
        if notes:
            sms_body += f"\n\n📝 Note: {notes[:100]}"  # Limiter les notes pour SMS
        
        # Envoyer le SMS via Twilio
        message = client.messages.create(
            body=sms_body,
            from_=twilio_phone,
            to=patient_phone
        )
        
        logger.info(f"✅ SMS envoyé avec succès: {message.sid}")
        logger.info(f"   Patient: {patient_name} ({patient_phone})")
        logger.info(f"   Rendez-vous: {appointment_date} à {appointment_time}")
        
        return {
            "success": True,
            "sms_sid": message.sid,
            "patient_phone": patient_phone,
            "patient_name": patient_name,
            "appointment_date": appointment_date,
            "appointment_time": appointment_time,
            "message": f"✅ SMS de confirmation envoyé à {patient_name} ({patient_phone})",
            "cost": "~0.075 CHF"  # Coût approximatif SMS international
        }
        
    except TwilioException as e:
        error_msg = f"❌ Erreur Twilio SMS: {e}"
        if hasattr(e, 'code') and e.code == 20003:
            error_msg += " - Vérifiez vos credentials Twilio (Account SID / Auth Token)"
        logger.error(error_msg)
        return {
            "success": False,
            "error": f"Erreur Twilio: {str(e)}",
            "error_code": getattr(e, 'code', 'unknown'),
            "patient_phone": patient_phone,
            "message": f"❌ Erreur d'authentification Twilio. Vérifiez vos credentials dans le fichier .env"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur générale SMS: {e}")
        return {
            "success": False,
            "error": str(e),
            "patient_phone": patient_phone,
            "message": f"❌ Erreur inattendue lors de l'envoi SMS: {str(e)}"
        }

@mcp.tool()
def send_medical_summary_sms(patient_phone: str, patient_name: str, summary_text: str) -> Dict:
    """
    Envoyer un SMS avec le résumé médical collecté lors de l'appel
    
    Args:
        patient_phone: Numéro de téléphone du patient
        patient_name: Nom du patient
        summary_text: Résumé médical collecté
    
    Returns:
        Dict avec le statut de l'envoi
    """
    logger.info(f"📱 Envoi résumé médical SMS: {patient_phone}")
    
    try:
        client = get_twilio_client()
        twilio_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        if not twilio_phone:
            raise Exception("❌ TWILIO_PHONE_NUMBER non configuré")
        
        # Template SMS résumé médical (version courte optimisée)
        sms_body = f"""🏥 Next Voice Labs - Résumé

Bonjour {patient_name},

Voici le résumé de votre appel médical:

{summary_text[:300]}...

📋 Dossier complet disponible lors de votre visite.

Merci!"""
        
        # Envoyer le SMS
        message = client.messages.create(
            body=sms_body,
            from_=twilio_phone,
            to=patient_phone
        )
        
        logger.info(f"✅ SMS résumé envoyé: {message.sid}")
        
        return {
            "success": True,
            "sms_sid": message.sid,
            "patient_phone": patient_phone,
            "patient_name": patient_name,
            "message": f"✅ SMS résumé médical envoyé à {patient_name}",
            "summary_length": len(summary_text)
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur envoi résumé SMS: {e}")
        return {
            "success": False,
            "error": str(e),
            "patient_phone": patient_phone,
            "message": f"❌ Erreur lors de l'envoi du résumé SMS: {str(e)}"
        }

@mcp.tool()
def send_test_sms(phone_number: str, message: str = "Test SMS depuis Next Voice Labs! 🏥") -> Dict:
    """
    Envoyer un SMS de test (pour vérifier la configuration)
    
    Args:
        phone_number: Numéro de téléphone de test
        message: Message de test personnalisé
    
    Returns:
        Dict avec le statut du test
    """
    logger.info(f"🧪 Test SMS vers: {phone_number}")
    
    try:
        client = get_twilio_client()
        twilio_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        message_obj = client.messages.create(
            body=message,
            from_=twilio_phone,
            to=phone_number
        )
        
        logger.info(f"✅ SMS test envoyé: {message_obj.sid}")
        
        return {
            "success": True,
            "sms_sid": message_obj.sid,
            "test_phone": phone_number,
            "message": f"✅ SMS de test envoyé avec succès à {phone_number}"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur test SMS: {e}")
        return {
            "success": False,
            "error": str(e),
            "test_phone": phone_number,
            "message": f"❌ Échec du test SMS: {str(e)}"
        }

if __name__ == "__main__":
    print("📱 Serveur MCP Twilio SMS démarré")
    print("💬 Fonctions disponibles:")
    print("  - send_appointment_sms: Envoyer confirmation de RDV")
    print("  - send_medical_summary_sms: Envoyer résumé médical")
    print("  - send_test_sms: Tester la configuration SMS")
    
    # Vérifier la configuration Twilio
    try:
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        phone_number = os.getenv('TWILIO_PHONE_NUMBER')
        
        print(f"📋 Configuration Twilio:")
        print(f"   Account SID: {'✅ Configuré' if account_sid else '❌ Manquant'}")
        print(f"   Auth Token: {'✅ Configuré' if auth_token else '❌ Manquant'}")
        print(f"   Phone Number: {phone_number if phone_number else '❌ Manquant'}")
        
        if account_sid and auth_token and phone_number:
            print("✅ Configuration Twilio complète")
        else:
            print("⚠️ Configuration Twilio incomplète - vérifiez le fichier .env")
            
    except Exception as e:
        print(f"❌ Erreur de configuration: {e}")
    
    mcp.run()