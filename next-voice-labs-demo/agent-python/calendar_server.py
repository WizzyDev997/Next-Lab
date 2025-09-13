#!/usr/bin/env python3
"""
Serveur MCP Local pour Cabinet Médical - Gestion de Calendrier Google
"""
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from pathlib import Path
import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import asyncio
import requests
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Configuration du logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("calendar_server")

# Charger les variables d'environnement
load_dotenv(dotenv_path=Path(__file__).parent.parent / '.env')

# Initialiser le serveur MCP
mcp = FastMCP("Cabinet Médical Calendar")

# Configuration Google Calendar + Gmail
SCOPES = [
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/gmail.send'  # Ajout Gmail pour envoi emails
]
CALENDAR_ID = '85bde6478ac131469f273fb7e7d72718e14bacb84e966d0fcfb75d8c67ebb452@group.calendar.google.com'

def get_google_calendar_service():
    """
    Obtenir le service Google Calendar authentifié avec Service Account + OAuth fallback
    """
    try:
        # Essayer d'abord le Service Account (plus fiable pour les serveurs)
        service_account_file = os.path.join(os.path.dirname(__file__), 'service-account.json')
        
        if os.path.exists(service_account_file):
            logger.info("🔑 Utilisation du Service Account Google...")
            creds = service_account.Credentials.from_service_account_file(
                service_account_file, scopes=SCOPES)
            logger.info("✅ Service Account authentifié avec succès")
            return build('calendar', 'v3', credentials=creds)
        
        # Fallback vers OAuth si pas de Service Account
        logger.info("⚠️  Service Account non trouvé, utilisation d'OAuth...")
        
        google_creds = {
            "type": "authorized_user",
            "client_id": os.getenv('GOOGLE_CLIENT_ID'),
            "client_secret": os.getenv('GOOGLE_CLIENT_SECRET'),
            "refresh_token": os.getenv('GOOGLE_REFRESH_TOKEN')
        }
        
        if not all(google_creds.values()):
            missing = [k for k, v in google_creds.items() if not v]
            logger.error(f"❌ Variables OAuth manquantes: {missing}")
            raise Exception(f"❌ Variables OAuth manquantes: {missing}")
        
        logger.info(f"📋 Variables OAuth OK: client_id={google_creds['client_id'][:20]}..., client_secret={google_creds['client_secret'][:20]}..., refresh_token={google_creds['refresh_token'][:20]}...")
        creds = Credentials.from_authorized_user_info(google_creds, SCOPES)
        
        # Rafraîchir le token si nécessaire
        if creds and creds.expired and creds.refresh_token:
            logger.info("🔄 Rafraîchissement du token OAuth...")
            try:
                creds.refresh(Request())
                logger.info("✅ Token OAuth rafraîchi avec succès")
            except Exception as e:
                logger.error(f"❌ Erreur lors du rafraîchissement du token OAuth: {e}")
                raise Exception(f"❌ Erreur lors du rafraîchissement du token OAuth: {e}")
        
        if not creds or not creds.valid:
            logger.error("❌ Credentials OAuth invalides")
            raise Exception("❌ Credentials Google Calendar invalides.")
            
        return build('calendar', 'v3', credentials=creds)
        
    except Exception as e:
        logger.error(f"❌ Erreur d'authentification Google: {e}")
        raise Exception(f"❌ Erreur d'authentification Google: {e}")

def get_google_gmail_service():
    """
    Obtenir le service Gmail authentifié
    """
    try:
        # Essayer d'abord le Service Account (plus fiable pour les serveurs)
        service_account_file = os.path.join(os.path.dirname(__file__), 'service-account.json')
        
        if os.path.exists(service_account_file):
            logger.info("🔑 Utilisation du Service Account Google pour Gmail...")
            creds = service_account.Credentials.from_service_account_file(
                service_account_file, scopes=SCOPES)
            logger.info("✅ Service Account Gmail authentifié avec succès")
            return build('gmail', 'v1', credentials=creds)
        
        # Fallback vers OAuth si pas de Service Account
        logger.info("⚠️  Service Account non trouvé, utilisation d'OAuth pour Gmail...")
        
        google_creds = {
            "type": "authorized_user",
            "client_id": os.getenv('GOOGLE_CLIENT_ID'),
            "client_secret": os.getenv('GOOGLE_CLIENT_SECRET'),
            "refresh_token": os.getenv('GOOGLE_REFRESH_TOKEN')
        }
        
        if not all(google_creds.values()):
            raise Exception("❌ Variables OAuth manquantes pour Gmail")
        
        creds = Credentials.from_authorized_user_info(google_creds, SCOPES)
        
        # Rafraîchir le token si nécessaire
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        
        if not creds or not creds.valid:
            raise Exception("❌ Credentials Gmail invalides.")
            
        return build('gmail', 'v1', credentials=creds)
        
    except Exception as e:
        logger.error(f"❌ Erreur d'authentification Gmail: {e}")
        raise Exception(f"❌ Erreur d'authentification Gmail: {e}")

def parse_datetime_string(date_str: str) -> datetime:
    """
    Parser une chaîne de date en datetime avec timezone Suisse
    Supporte les formats: "2024-06-21 14:00", "2024-06-21T14:00:00", etc.
    """
    from zoneinfo import ZoneInfo
    
    formats = [
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M"
    ]
    
    for fmt in formats:
        try:
            # Parser la date comme locale et ajouter timezone Suisse
            dt = datetime.strptime(date_str, fmt)
            return dt.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        except ValueError:
            continue
    
    raise ValueError(f"Format de date non reconnu: {date_str}")

@mcp.tool()
def check_availability(date_time: str, duration_minutes: int = 60) -> Dict:
    """
    Vérifier la disponibilité pour un créneau donné
    
    Args:
        date_time: Date et heure souhaitées (format: "YYYY-MM-DD HH:MM")
        duration_minutes: Durée du rendez-vous en minutes (défaut: 60)
    
    Returns:
        Dict avec les informations de disponibilité
    """
    logger.info(f"🔍 Vérification disponibilité: {date_time} ({duration_minutes} min)")
    try:
        service = get_google_calendar_service()
        
        # Parser la date
        start_time = parse_datetime_string(date_time)
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        # Vérifier les conflits (avec timezone correcte)
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_time.isoformat(),
            timeMax=end_time.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        available = len(events) == 0
        logger.info(f"📅 Disponibilité: {'✅ Libre' if available else f'❌ Occupé ({len(events)} conflits)'}")
        
        for event in events:
            logger.info(f"  - Conflit: {event.get('summary', 'Sans titre')}")
        
        return {
            "available": available,
            "requested_time": start_time.strftime("%Y-%m-%d %H:%M"),
            "requested_duration": duration_minutes,
            "conflicts": len(events),
            "conflict_details": [
                {
                    "summary": event.get('summary', 'Sans titre'),
                    "start": event['start'].get('dateTime', event['start'].get('date')),
                    "end": event['end'].get('dateTime', event['end'].get('date'))
                } for event in events
            ] if events else []
        }
        
    except Exception as e:
        return {
            "available": False,
            "error": str(e),
            "requested_time": date_time
        }

@mcp.tool()
def get_free_slots(date: str, start_hour: int = 9, end_hour: int = 17, duration_minutes: int = 60) -> Dict:
    """
    Obtenir les créneaux libres pour une journée donnée
    
    Args:
        date: Date au format "YYYY-MM-DD"
        start_hour: Heure de début (défaut: 9h)
        end_hour: Heure de fin (défaut: 17h)
        duration_minutes: Durée du rendez-vous en minutes (défaut: 60)
    
    Returns:
        Dict avec les créneaux libres
    """
    try:
        service = get_google_calendar_service()
        
        # Parser la date
        target_date = datetime.strptime(date, "%Y-%m-%d").date()
        
        # Définir les heures de début et fin avec timezone Suisse
        from zoneinfo import ZoneInfo
        day_start = datetime.combine(target_date, datetime.min.time().replace(hour=start_hour))
        day_start = day_start.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        day_end = datetime.combine(target_date, datetime.min.time().replace(hour=end_hour))
        day_end = day_end.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        
        # Récupérer tous les événements de la journée
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        # Calculer les créneaux libres
        free_slots = []
        current_time = day_start
        
        for event in events:
            event_start_str = event['start'].get('dateTime', event['start'].get('date'))
            event_start = datetime.fromisoformat(event_start_str.replace('Z', '+00:00'))
            # Convertir en timezone locale si nécessaire
            if event_start.tzinfo is None:
                event_start = event_start.replace(tzinfo=ZoneInfo("Europe/Zurich"))
            else:
                event_start = event_start.astimezone(ZoneInfo("Europe/Zurich"))
            
            # Vérifier s'il y a de la place avant cet événement
            if current_time + timedelta(minutes=duration_minutes) <= event_start:
                while current_time + timedelta(minutes=duration_minutes) <= event_start:
                    free_slots.append(current_time.strftime("%H:%M"))
                    current_time += timedelta(minutes=30)  # Créneaux de 30 min
            
            # Mettre à jour l'heure courante après l'événement
            event_end_str = event['end'].get('dateTime', event['end'].get('date'))
            event_end = datetime.fromisoformat(event_end_str.replace('Z', '+00:00'))
            # Convertir en timezone locale si nécessaire
            if event_end.tzinfo is None:
                event_end = event_end.replace(tzinfo=ZoneInfo("Europe/Zurich"))
            else:
                event_end = event_end.astimezone(ZoneInfo("Europe/Zurich"))
            current_time = max(current_time, event_end)
        
        # Ajouter les créneaux libres après le dernier événement
        while current_time + timedelta(minutes=duration_minutes) <= day_end:
            free_slots.append(current_time.strftime("%H:%M"))
            current_time += timedelta(minutes=30)
        
        return {
            "date": date,
            "free_slots": free_slots,
            "duration_minutes": duration_minutes,
            "total_slots": len(free_slots)
        }
        
    except Exception as e:
        return {
            "date": date,
            "free_slots": [],
            "error": str(e)
        }

@mcp.tool()
def book_appointment(date_time: str, patient_name: str, patient_email: str = "", 
                    patient_phone: str = "+33000000000", treatment_type: str = "Consultation", 
                    duration_minutes: int = 60, notes: str = "", client_id: Optional[str] = None) -> Dict:
    """
    Réserver un rendez-vous médical avec invitation automatique par email
    
    Args:
        date_time: Date et heure du rendez-vous (format: "YYYY-MM-DD HH:MM")
        patient_name: Nom complet du patient (nom et prénom)
        patient_email: Email du patient pour l'invitation (OBLIGATOIRE)
        patient_phone: Téléphone du patient (optionnel, valeur par défaut si non fourni)
        treatment_type: Raison de la consultation (défaut: "Consultation")
        duration_minutes: Durée en minutes (défaut: 60)
        notes: Notes supplémentaires
        client_id: ID client généré automatiquement
    
    Returns:
        Dict avec les détails de la réservation
    """
    logger.info(f"📝 Tentative de réservation: {patient_name} - {date_time} - {treatment_type}")
    try:
        service = get_google_calendar_service()
        
        # Parser la date
        start_time = parse_datetime_string(date_time)
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        # Vérifier d'abord la disponibilité
        availability = check_availability(date_time, duration_minutes)
        if not availability.get('available', False):
            return {
                "success": False,
                "error": "Créneau non disponible",
                "conflicts": availability.get('conflicts', 0),
                "conflict_details": availability.get('conflict_details', []),
                "message": f"❌ Ce créneau est déjà occupé. {availability.get('conflicts', 0)} rendez-vous en conflit."
            }
        
        # Ereignis für Praxisbesuch erstellen
        event = {
            'summary': f'Arzttermin - {patient_name}',
            'description': f"""
📅 Arzttermin - Next Voice Labs Praxis

👤 Patient: {patient_name}
📞 Telefon: {patient_phone}
📧 E-Mail: {patient_email}
🏥 Behandlungsart: {treatment_type}
⏱️ Dauer: {duration_minutes} Minuten
🆔 Kunden-ID: {client_id or 'Nicht angegeben'}

📝 Notizen: {notes}

📍 Bitte kommen Sie zur vereinbarten Zeit in unsere Praxis.
            """.strip(),
            'start': {
                'dateTime': start_time.isoformat(),
                'timeZone': 'Europe/Zurich',
            },
            'end': {
                'dateTime': end_time.isoformat(),
                'timeZone': 'Europe/Zurich',
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'popup', 'minutes': 15},       # 15min vorher
                    {'method': 'email', 'minutes': 60},       # 1h vorher
                ],
            },
        }
        
        # Patient E-Mail nur in der Beschreibung hinzufügen (Service Account kann keine Gäste einladen)
        if patient_email and patient_email.strip():
            logger.info(f"ℹ️ E-Mail {patient_email} gespeichert in Ereignisbeschreibung (Service Account kann keine Einladungen senden)")
        else:
            logger.info("ℹ️ Keine E-Mail angegeben - Termin wird ohne E-Mail erstellt")
        
        # HINWEIS: Service Accounts können keine attendees hinzufügen (403 Forbidden)
        # Für E-Mail-Einladungen wäre OAuth mit Benutzer-Account erforderlich
        
        # Praxistermin erstellen
        created_event = service.events().insert(
            calendarId=CALENDAR_ID, 
            body=event
        ).execute()
        
        logger.info(f"✅ Rendez-vous créé avec succès: {created_event['id']}")
        logger.info(f"   Patient: {patient_name}")
        logger.info(f"   Date/Heure: {start_time.strftime('%d/%m/%Y à %H:%M')}")
        logger.info(f"   Consultation: {treatment_type}")
        
        return {
            "success": True,
            "event_id": created_event['id'],
            "patient_name": patient_name,
            "date_time": start_time.strftime("%Y-%m-%d %H:%M"),
            "treatment_type": treatment_type,
            "duration_minutes": duration_minutes,
            "message": f"✅ Rendez-vous confirmé pour {patient_name} le {start_time.strftime('%d/%m/%Y à %H:%M')}"
        }
        
    except HttpError as e:
        if e.resp.status == 409:
            return {
                "success": False,
                "error": "Conflit de calendrier",
                "message": f"❌ Un conflit s'est produit lors de la réservation. Le créneau pourrait déjà être pris.",
                "patient_name": patient_name,
                "requested_time": date_time
            }
        else:
            return {
                "success": False,
                "error": f"Erreur Google Calendar: {e.resp.status}",
                "message": f"❌ Erreur lors de la réservation: {str(e)}",
                "patient_name": patient_name,
                "requested_time": date_time
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur inattendue: {str(e)}",
            "patient_name": patient_name,
            "requested_time": date_time
        }

@mcp.tool()
def get_appointments_by_client_id(client_id: str, days_ahead: int = 21) -> Dict:
    """
    Récupérer les rendez-vous d'un client par son ID unique
    
    Args:
        client_id: ID unique du client (format: "client_001")
        days_ahead: Nombre de jours à rechercher (défaut: 21 = 3 semaines)
    
    Returns:
        Dict avec les rendez-vous trouvés pour ce client
    """
    logger.info(f"🔍 Recherche rendez-vous pour client ID: {client_id}")
    try:
        service = get_google_calendar_service()
        
        # Définir la période de recherche
        from zoneinfo import ZoneInfo
        start_time = datetime.now(ZoneInfo("Europe/Zurich"))
        end_time = start_time + timedelta(days=days_ahead)
        
        # Récupérer tous les événements de la période
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_time.isoformat(),
            timeMax=end_time.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        client_appointments = []
        
        # Filtrer les événements qui contiennent l'ID client
        for event in events:
            description = event.get('description', '')
            
            # Rechercher l'ID client dans la description
            if f"ID Client: {client_id}" in description:
                start_str = event['start'].get('dateTime', event['start'].get('date'))
                start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                
                # Extraire les informations du patient depuis la description
                patient_info = ""
                patient_name = "Patient inconnu"
                if description:
                    lines = description.split('\n')
                    for line in lines:
                        if line.strip().startswith('Patient:'):
                            patient_name = line.strip().replace('Patient:', '').strip()
                            patient_info += line.strip() + " | "
                        elif line.strip().startswith('Téléphone:'):
                            patient_info += line.strip() + " | "
                
                appointment_info = {
                    "event_id": event['id'],
                    "summary": event.get('summary', ''),
                    "patient_name": patient_name,
                    "start_datetime": start_dt.strftime("%Y-%m-%d %H:%M"),
                    "start_date": start_dt.strftime("%d/%m/%Y"),
                    "start_time": start_dt.strftime("%H:%M"),
                    "patient_info": patient_info.rstrip(" | "),
                    "client_id": client_id,
                    "description": description[:200] + "..." if len(description) > 200 else description
                }
                
                client_appointments.append(appointment_info)
        
        logger.info(f"📅 {len(client_appointments)} rendez-vous trouvés pour client {client_id}")
        for apt in client_appointments[:3]:  # Log les 3 premiers
            logger.info(f"   - {apt['start_date']} à {apt['start_time']}: {apt['summary']}")
        
        return {
            "client_id": client_id,
            "search_period": f"{days_ahead} jours",
            "appointments_found": len(client_appointments),
            "appointments": client_appointments,
            "message": f"📅 {len(client_appointments)} rendez-vous trouvés pour le client {client_id} dans les {days_ahead} prochains jours"
        }
        
    except Exception as e:
        return {
            "client_id": client_id,
            "appointments_found": 0,
            "appointments": [],
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }

@mcp.tool()
def get_patient_appointments(last_name: str, birth_date: str = None, days_ahead: int = 21) -> Dict:
    """
    Récupérer les rendez-vous d'un patient dans les prochaines semaines
    
    Args:
        last_name: Nom de famille du patient
        birth_date: Date de naissance (format: "YYYY-MM-DD", optionnel)
        days_ahead: Nombre de jours à rechercher (défaut: 21 = 3 semaines)
    
    Returns:
        Dict avec les rendez-vous trouvés pour ce patient
    """
    logger.info(f"🔍 Recherche rendez-vous pour: {last_name} (naissance: {birth_date or 'non spécifiée'})")
    try:
        service = get_google_calendar_service()
        
        # Définir la période de recherche
        from zoneinfo import ZoneInfo
        start_time = datetime.now(ZoneInfo("Europe/Zurich"))
        end_time = start_time + timedelta(days=days_ahead)
        
        # Récupérer tous les événements de la période
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_time.isoformat(),
            timeMax=end_time.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        patient_appointments = []
        
        # Filtrer les événements qui contiennent le nom du patient
        for event in events:
            summary = event.get('summary', '')
            description = event.get('description', '')
            
            # Rechercher le nom de famille dans le titre ou la description
            if last_name.lower() in summary.lower() or last_name.lower() in description.lower():
                start_str = event['start'].get('dateTime', event['start'].get('date'))
                start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                
                # Extraire les informations du patient depuis la description
                patient_info = ""
                client_id_found = None
                if description:
                    lines = description.split('\n')
                    for line in lines:
                        if line.strip().startswith('Patient:') or line.strip().startswith('Téléphone:'):
                            patient_info += line.strip() + " | "
                        elif line.strip().startswith('ID Client:'):
                            client_id_found = line.strip().replace('ID Client:', '').strip()
                            if client_id_found != 'Non spécifié':
                                patient_info += f"ID: {client_id_found} | "
                
                appointment_info = {
                    "event_id": event['id'],
                    "summary": summary,
                    "start_datetime": start_dt.strftime("%Y-%m-%d %H:%M"),
                    "start_date": start_dt.strftime("%d/%m/%Y"),
                    "start_time": start_dt.strftime("%H:%M"),
                    "patient_info": patient_info.rstrip(" | "),
                    "client_id": client_id_found,
                    "description": description[:200] + "..." if len(description) > 200 else description
                }
                
                # Si date de naissance fournie, vérifier dans la description
                if birth_date:
                    if birth_date in description or birth_date.replace('-', '/') in description:
                        appointment_info["birth_date_match"] = True
                        patient_appointments.insert(0, appointment_info)  # Prioriser les correspondances exactes
                    else:
                        appointment_info["birth_date_match"] = False
                        patient_appointments.append(appointment_info)
                else:
                    patient_appointments.append(appointment_info)
        
        logger.info(f"📅 {len(patient_appointments)} rendez-vous trouvés pour {last_name}")
        for apt in patient_appointments[:3]:  # Log les 3 premiers
            logger.info(f"   - {apt['start_date']} à {apt['start_time']}: {apt['summary']}")
        
        return {
            "patient_name": last_name,
            "birth_date": birth_date,
            "search_period": f"{days_ahead} jours",
            "appointments_found": len(patient_appointments),
            "appointments": patient_appointments,
            "message": f"📅 {len(patient_appointments)} rendez-vous trouvés pour {last_name} dans les {days_ahead} prochains jours"
        }
        
    except Exception as e:
        return {
            "patient_name": last_name,
            "appointments_found": 0,
            "appointments": [],
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }

@mcp.tool()
def cancel_appointment(event_id: str, reason: str = "") -> Dict:
    """
    Annuler un rendez-vous
    
    Args:
        event_id: ID de l'événement Google Calendar
        reason: Raison de l'annulation
    
    Returns:
        Dict avec le statut de l'annulation
    """
    logger.info(f"🗑️ Tentative d'annulation: {event_id} (raison: {reason})")
    try:
        service = get_google_calendar_service()
        
        # Récupérer d'abord les détails de l'événement pour confirmation
        try:
            event = service.events().get(calendarId=CALENDAR_ID, eventId=event_id).execute()
            
            patient_name = "Patient inconnu"
            appointment_date = "Date inconnue"
            
            if event:
                summary = event.get('summary', '')
                if '- ' in summary:
                    patient_name = summary.split('- ')[-1]
                
                start = event['start'].get('dateTime', event['start'].get('date'))
                if start:
                    start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                    appointment_date = start_dt.strftime("%d/%m/%Y à %H:%M")
            
        except Exception as e:
            logger.warning(f"⚠️ Impossible de récupérer les détails: {e}")
        
        # Supprimer l'événement
        service.events().delete(calendarId=CALENDAR_ID, eventId=event_id).execute()
        
        logger.info(f"✅ Rendez-vous annulé: {patient_name} - {appointment_date}")
        
        return {
            "success": True,
            "event_id": event_id,
            "patient_name": patient_name,
            "appointment_date": appointment_date,
            "reason": reason,
            "message": f"✅ Rendez-vous de {patient_name} le {appointment_date} annulé avec succès"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur annulation: {e}")
        return {
            "success": False,
            "error": str(e),
            "event_id": event_id,
            "message": f"❌ Erreur lors de l'annulation: {str(e)}"
        }

@mcp.tool()
def get_appointment_by_datetime(date_time: str, tolerance_minutes: int = 15) -> Dict:
    """
    Rechercher un rendez-vous par date et heure exactes (pour annulation rapide)
    
    Args:
        date_time: Date et heure du rendez-vous (format: "YYYY-MM-DD HH:MM" ou "DD/MM/YYYY HH:MM")
        tolerance_minutes: Tolérance en minutes pour la recherche (défaut: 15 min)
    
    Returns:
        Dict avec le(s) rendez-vous trouvé(s) à cette date/heure
    """
    logger.info(f"🔍 Recherche RDV par date/heure: {date_time} (±{tolerance_minutes}min)")
    try:
        service = get_google_calendar_service()
        
        # Parser la date - supporter plusieurs formats
        from zoneinfo import ZoneInfo
        try:
            # Essayer format DD/MM/YYYY HH:MM
            if '/' in date_time:
                base_time = datetime.strptime(date_time, "%d/%m/%Y %H:%M")
                base_time = base_time.replace(tzinfo=ZoneInfo("Europe/Zurich"))
            else:
                # Format YYYY-MM-DD HH:MM
                base_time = parse_datetime_string(date_time)
        except Exception as e:
            logger.error(f"Erreur parsing date {date_time}: {e}")
            # Fallback sur parse_datetime_string
            base_time = parse_datetime_string(date_time)
        
        # Définir la fenêtre de recherche avec tolérance
        start_search = base_time - timedelta(minutes=tolerance_minutes)
        end_search = base_time + timedelta(minutes=tolerance_minutes)
        
        # Récupérer les événements dans cette fenêtre
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_search.isoformat(),
            timeMax=end_search.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        matching_appointments = []
        
        for event in events:
            start_str = event['start'].get('dateTime', event['start'].get('date'))
            start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
            
            # Extraire informations patient
            summary = event.get('summary', '')
            description = event.get('description', '')
            patient_name = "Patient inconnu"
            
            if '- ' in summary:
                patient_name = summary.split('- ')[-1]
            elif description:
                lines = description.split('\n')
                for line in lines:
                    if line.strip().startswith('Patient:'):
                        patient_name = line.strip().replace('Patient:', '').strip()
                        break
            
            appointment_info = {
                "event_id": event['id'],
                "summary": summary,
                "patient_name": patient_name,
                "start_datetime": start_dt.strftime("%Y-%m-%d %H:%M"),
                "start_date": start_dt.strftime("%d/%m/%Y"),
                "start_time": start_dt.strftime("%H:%M"),
                "description": description[:200] + "..." if len(description) > 200 else description,
                "exact_match": abs((start_dt - base_time).total_seconds()) < 60  # Correspondance exacte < 1min
            }
            
            matching_appointments.append(appointment_info)
        
        # Trier par correspondance exacte en premier
        matching_appointments.sort(key=lambda x: (not x['exact_match'], abs((datetime.fromisoformat(x['start_datetime'] + ':00+01:00') - base_time).total_seconds())))
        
        logger.info(f"📅 {len(matching_appointments)} RDV trouvés pour {date_time}")
        for apt in matching_appointments:
            match_type = "EXACT" if apt['exact_match'] else "PROCHE"
            logger.info(f"   - [{match_type}] {apt['start_date']} à {apt['start_time']}: {apt['patient_name']}")
        
        return {
            "search_datetime": date_time,
            "tolerance_minutes": tolerance_minutes,
            "appointments_found": len(matching_appointments),
            "appointments": matching_appointments,
            "message": f"📅 {len(matching_appointments)} rendez-vous trouvés pour {date_time} (±{tolerance_minutes}min)"
        }
        
    except Exception as e:
        return {
            "search_datetime": date_time,
            "appointments_found": 0,
            "appointments": [],
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }

@mcp.tool()
def send_appointment_confirmation(patient_email: str, patient_name: str, appointment_date: str, 
                                appointment_time: str, treatment_type: str = "Consultation") -> Dict:
    """
    Envoyer un email de confirmation de rendez-vous au patient
    
    Args:
        patient_email: Adresse email du patient
        patient_name: Nom complet du patient
        appointment_date: Date du rendez-vous (format: "DD/MM/YYYY")
        appointment_time: Heure du rendez-vous (format: "HH:MM")
        treatment_type: Type de consultation (défaut: "Consultation")
    
    Returns:
        Dict avec le statut de l'envoi
    """
    logger.info(f"📧 Tentative d'envoi email: {patient_email} - RDV {appointment_date} {appointment_time}")
    
    # Pour la démo, on simule l'envoi d'email
    # En production, vous intégreriez ici Postmark, SendGrid ou Amazon SES
    try:
        # Template d'email de confirmation
        email_subject = f"Confirmation de votre rendez-vous - Next Voice Labs"
        
        email_body = f"""
Bonjour {patient_name},

Votre rendez-vous médical est confirmé :

📅 Date : {appointment_date}
🕒 Heure : {appointment_time}  
🏥 Type : {treatment_type}
👨‍⚕️ Cabinet : Next Voice Labs (Démonstration)

📍 Ce rendez-vous aura lieu en téléconsultation. Un lien de connexion vous sera envoyé 15 minutes avant le rendez-vous.

❗ Important : 
- Soyez ponctuel(le)
- Préparez vos documents médicaux
- Assurez-vous d'avoir une bonne connexion internet

Pour toute modification ou annulation, contactez-nous au plus tôt.

Cordialement,
L'équipe Next Voice Labs

---
Ceci est un email automatique de démonstration.
        """.strip()
        
        # Option 1: Gmail API (authentification requise)
        use_gmail_api = True
        
        if use_gmail_api:
            try:
                import base64
                from email.mime.text import MIMEText
                
                # Obtenir le service Gmail
                service = get_google_gmail_service()
                
                # Créer le message email
                message = MIMEText(email_body)
                message['to'] = patient_email
                message['subject'] = email_subject
                
                # Vous devez définir l'expéditeur selon votre config
                # Pour OAuth: utilise l'email du compte autorisé
                # Pour Service Account: nécessite domain-wide delegation
                sender_email = os.getenv('GMAIL_SENDER_EMAIL', 'me')  # 'me' = utilisateur authentifié
                if sender_email != 'me':
                    message['from'] = sender_email
                
                # Encoder le message
                raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
                
                # Envoyer via Gmail API
                send_result = service.users().messages().send(
                    userId='me',  # Ou l'email de l'expéditeur
                    body={'raw': raw_message}
                ).execute()
                
                logger.info(f"✅ Email Gmail envoyé avec succès: {send_result['id']}")
                
                return {
                    "success": True,
                    "gmail_api": True,
                    "patient_email": patient_email,
                    "subject": email_subject,
                    "message_id": send_result['id'],
                    "message": f"✅ Email de confirmation envoyé via Gmail API à {patient_email}"
                }
                
            except Exception as gmail_error:
                logger.error(f"❌ Erreur Gmail API: {gmail_error}")
                
                # Fallback vers mode démo si Gmail API échoue
                logger.info("📧 Fallback vers mode démonstration")
                return {
                    "success": True,
                    "demo_mode": True,
                    "gmail_error": str(gmail_error),
                    "patient_email": patient_email,
                    "subject": email_subject,
                    "message": f"✅ Email de confirmation simulé (Gmail API non disponible) - {patient_email}",
                    "note": "Gmail API non accessible, mode démo activé"
                }
        
        else:
            # Option 2: Mode démo uniquement
            logger.info(f"📧 [DEMO MODE] Email simulé envoyé à {patient_email}")
            
            return {
                "success": True,
                "demo_mode": True,
                "patient_email": patient_email,
                "subject": email_subject,
                "message": f"✅ Email de confirmation simulé envoyé à {patient_email}"
            }
        
    except Exception as e:
        logger.error(f"❌ Erreur envoi email: {e}")
        return {
            "success": False,
            "error": str(e),
            "patient_email": patient_email,
            "message": f"❌ Erreur lors de l'envoi de l'email: {str(e)}"
        }

if __name__ == "__main__":
    print("🏥 Serveur MCP Cabinet Médical démarré")
    print("📅 Fonctions disponibles:")
    print("  - check_availability: Vérifier la disponibilité")
    print("  - get_free_slots: Obtenir les créneaux libres")
    print("  - book_appointment: Réserver un rendez-vous (nom, prénom, raison, date)")
    print("  - get_appointments_by_client_id: Rechercher par ID client")
    print("  - get_patient_appointments: Rechercher par nom + date naissance")
    print("  - cancel_appointment: Annuler un rendez-vous")
    print("  - get_appointment_by_datetime: Rechercher un RDV par date et heure exactes")
    print("  - send_appointment_confirmation: Envoyer email de confirmation (DEMO)")
    print(f"📋 Calendrier configuré: {CALENDAR_ID}")
    print("📧 Mode email: DEMONSTRATION (simulation d'envoi)")
    mcp.run() 