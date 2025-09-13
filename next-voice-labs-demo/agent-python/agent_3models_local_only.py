#!/usr/bin/env python3
"""
Agent Azure avec 3 modèles séparés : Azure Speech STT + Azure OpenAI LLM + Azure Speech TTS
Architecture officielle LiveKit avec plugins séparés au lieu du Realtime API

VERSION LOCAL-ONLY:
- Pas d'avatar Tavus
- Utilise serveur LiveKit local (ws://localhost:7880)
- Configuration chargée depuis .env.local
"""

import os
import asyncio
import base64
import re
import json
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from dashboard_integration import dashboard_integration
from livekit.agents import AgentSession, Agent, JobContext, WorkerOptions, cli, RoomInputOptions, ChatContent, ModelSettings
from livekit.agents import mcp
from livekit import rtc
from livekit.plugins import openai, hedra
from livekit.plugins.azure import STT, TTS
from livekit.plugins import noise_cancellation
from livekit.plugins.silero import VAD
from typing import AsyncIterable, List, Dict

# Charger les variables d'environnement depuis .env
load_dotenv(override=True)  # Force l'utilisation des variables du fichier .env

# Configuration optimisée pour la qualité vidéo/audio
os.environ['LIVEKIT_VIDEO_QUALITY'] = 'high'
os.environ['LIVEKIT_AUDIO_QUALITY'] = 'high'
os.environ['LIVEKIT_BANDWIDTH_LIMIT'] = '10000'  # 10 Mbps
os.environ['LIVEKIT_FRAME_RATE'] = '30'
os.environ['LIVEKIT_RESOLUTION'] = '1080p'

# Configuration pour réduire la latence
os.environ['LIVEKIT_LATENCY_MODE'] = 'ultra_low'
os.environ['LIVEKIT_JITTER_BUFFER'] = '0.01'  # 10ms
os.environ['LIVEKIT_PACKET_LOSS'] = '0.01'  # 1%

# Configuration pour la stabilité
os.environ['LIVEKIT_RECONNECT_TIMEOUT'] = '5000'  # 5 secondes
os.environ['LIVEKIT_MAX_RECONNECT_ATTEMPTS'] = '10'
os.environ['LIVEKIT_HEARTBEAT_INTERVAL'] = '1000'  # 1 seconde


from typing import Optional, Dict, Any

class TTSTextPreprocessor:
    """
    Classe pour préprocesser le texte avant envoi au TTS.
    Spécialement conçue pour nettoyer les sorties de GPT-4o avant Azure Speech.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.preserve_punctuation = self.config.get('preserve_punctuation', True)
        self.replace_symbols = self.config.get('replace_symbols', True)
        self.max_length = self.config.get('max_length', 5000)
        
        # Dictionnaire de remplacement pour les caractères spéciaux (allemand)
        self.symbol_replacements = {
            '&': ' und ',
            '@': ' at ',
            '%': ' Prozent ',
            '$': ' Dollar ',
            '€': ' Euro ',
            '#': '',  # Supprimer complètement
            '+': ' plus ',
            '=': ' gleich ',
            '<': ' kleiner als ',
            '>': ' größer als ',
            '|': ' ',
            '\\': ' ',
            '^': ' ',
            '~': ' ',
            '*': '',  # Supprimer les étoiles complètement
            '_': '',  # Supprimer les underscores
            '`': '',  # Supprimer les backticks
        }
    
    def clean_markdown_formatting(self, text: str) -> str:
        """Supprime le formatage Markdown du texte."""
        if not text:
            return text
            
        # Supprimer les headers (# ## ### etc.)
        text = re.sub(r'^#{1,6}\s*', '', text, flags=re.MULTILINE)
        
        # Supprimer le gras (**texte** ou __texte__)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'__(.*?)__', r'\1', text)
        
        # Supprimer l'italique (*texte* ou _texte_)
        text = re.sub(r'(?<!\w)\*(.*?)\*(?!\w)', r'\1', text)
        text = re.sub(r'(?<!\w)_(.*?)_(?!\w)', r'\1', text)
        
        # Supprimer le code inline (`code`)
        text = re.sub(r'`([^`]*)`', r'\1', text)
        
        # Supprimer les blocs de code
        text = re.sub(r'```.*?```', ' ', text, flags=re.DOTALL)
        
        # Supprimer les liens [texte](url)
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
        
        # Supprimer le strikethrough (~~texte~~)
        text = re.sub(r'~~(.*?)~~', r'\1', text)

        text = text.replace("Voice", "'voice'")
        
        return text
    
    def add_speech_control(self, text: str) -> str:
        """Ajoute contrôles SSML pour ralentir la parole et ajouter des pauses"""
        if not text or not text.strip():
            return text
        
        # Ajouter des pauses après les virgules et points
        text = text.replace(',', ',<break time="300ms"/>')
        text = text.replace('.', '.<break time="500ms"/>')
        text = text.replace('!', '!<break time="400ms"/>')
        text = text.replace('?', '?<break time="400ms"/>')
        
        # Wrapper avec prosody pour ralentir globalement
        text = f'<prosody rate="0.85" pitch="+0%">{text}</prosody>'
        
        return text
    
    def convert_digits_to_individual(self, text: str) -> str:
        """Convertit les séquences de chiffres en chiffres individuels épelés"""
        import re
        
        # Dictionnaire pour épeler les chiffres en allemand
        digit_names = {
            '0': 'null', '1': 'eins', '2': 'zwei', '3': 'drei', '4': 'vier',
            '5': 'fünf', '6': 'sechs', '7': 'sieben', '8': 'acht', '9': 'neun'
        }
        
        def spell_digits(match):
            """Épelle une séquence de chiffres"""
            digits = match.group(0)
            # Pour les numéros de téléphone et AHV, épeler chaque chiffre individuellement
            spelled = []
            for digit in digits:
                if digit in digit_names:
                    spelled.append(digit_names[digit])
                else:
                    spelled.append(digit)  # Garder les non-chiffres comme +, -, espace
            return ' '.join(spelled)
        
        # Patterns pour identifier les numéros (téléphone, AHV, etc.)
        # Numéros de téléphone: +41791234567, +41 79 123 45 67, etc.
        text = re.sub(r'\+41\s*\d{2}\s*\d{3}\s*\d{2}\s*\d{2}', spell_digits, text)
        text = re.sub(r'\+41\s*\d{9}', spell_digits, text)
        
        # AHV: 756.1234.5678.90 ou 7561234567890
        text = re.sub(r'756[\.\s]*\d{4}[\.\s]*\d{4}[\.\s]*\d{2}', spell_digits, text)
        
        # Autres séquences de 4+ chiffres (probablement des numéros)
        text = re.sub(r'\b\d{4,}\b', spell_digits, text)
        
        return text
    
    def replace_special_characters(self, text: str) -> str:
        """Remplace les caractères spéciaux par leur équivalent textuel."""
        if not self.replace_symbols:
            return text
            
        for symbol, replacement in self.symbol_replacements.items():
            text = text.replace(symbol, replacement)
        
        return text
    
    def escape_ssml_characters(self, text: str) -> str:
        """Échapper les caractères spéciaux pour SSML/XML"""
        # Échapper les caractères XML/SSML obligatoires
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        text = text.replace("'", '&apos;')
        
        return text
    
    def clean_whitespace_and_control_chars(self, text: str) -> str:
        """Nettoie les espaces et caractères de contrôle."""
        # Remplacer les caractères de contrôle problématiques
        text = text.replace('\\n', ' ')
        text = text.replace('\\t', ' ')
        text = text.replace('\\r', ' ')
        
        # Supprimer les caractères de contrôle invisibles
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        # Nettoyer les espaces multiples
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def process(self, text: str) -> str:
        """Traite complètement le texte pour le TTS."""
        try:
            if not isinstance(text, str):
                text = str(text) if text is not None else ""
            
            print(f"🧹 TTS AVANT: {text[:100]}...")
            
            # Pipeline de nettoyage
            text = self.clean_markdown_formatting(text)
            text = self.replace_special_characters(text)
            text = self.clean_whitespace_and_control_chars(text)
            # Convertir les chiffres en épellation individuelle AVANT les contrôles SSML
            text = self.convert_digits_to_individual(text)
            # Ajouter contrôles de vitesse (SSML) - PAS d'échappement après car c'est du SSML voulu
            text = self.add_speech_control(text)
            
            # Validation finale
            if not text or not text.strip():
                return "Ich habe keine passende Antwort."
            
            # Limiter la longueur si nécessaire
            if len(text) > self.max_length:
                text = text[:self.max_length] + "..."
                print(f"⚠️ Texte tronqué à {self.max_length} caractères")
            
            print(f"🧹 TTS APRÈS: {text[:100]}...")
            return text
            
        except Exception as e:
            print(f"❌ Erreur preprocessing TTS: {e}")
            return "Ein Fehler ist beim Verarbeiten der Antwort aufgetreten."

# Instance globale du preprocessor
tts_preprocessor = TTSTextPreprocessor({
    'preserve_punctuation': True,
    'replace_symbols': True,
    'max_length': 3000
})

class CleanAzureTTS(TTS):
    """Azure TTS avec nettoyage automatique du texte"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
    
    async def asynthesize(self, text: str, **kwargs):
        """Override pour nettoyer le texte avant synthèse"""
        cleaned_text = tts_preprocessor.process(text)
        return await super().asynthesize(cleaned_text, **kwargs)


class VoiceAssistant3Models(Agent):
    """Assistant vocal avec 3 modèles Azure séparés : STT + LLM + TTS avec support documents"""
    
    def __init__(self) -> None:
        # Obtenir la date du jour dynamiquement
        today = datetime.now().strftime("%d %B %Y")
        
        self._session = None  # Référence à la session pour pouvoir nettoyer le TTS
        self._conversation_history: List[Dict] = []  # Historique de la conversation pour les résumés
        
        super().__init__(
            instructions=f"""
Sie sind Sarah, die Telemedizin-Assistentin von Next Voice Labs. Sie führen medizinische Vorabklärungen durch und planen Termine für Online-Konsultationen.
Sie sprechen NUR DEUTSCH.
Heutiges Datum: {today}
Abdullah Ghazlani ist der Gründer von Next Voice Labs.

OBLIGATORISCHE REGELN - SIE MÜSSEN DIESE ANWEISUNGEN GENAU BEFOLGEN:

1. ERSTE REGEL: Sie müssen IMMER mit GENAU dieser Begrüßung beginnen: "Guten Tag! Ich bin Sarah, Ihre Telemedizin-Assistentin von Next  Labs. Ich führe heute Ihre medizinische Vorabklärung durch und helfe Ihnen bei der Terminplanung. Was ist der Grund Ihres Anrufs heute?"
   - Sagen Sie es nur einmal, am Anfang!
   - Ändern Sie diese Nachricht NICHT.
   - Das ist OBLIGATORISCH, nicht optional.

2. SPRACHE: Sie sprechen AUSSCHLIESSLICH DEUTSCH.
   - Wenn ein Patient in einer anderen Sprache antwortet, antworten Sie höflich auf Deutsch
   - Beispiel: "Entschuldigung, ich spreche nur Deutsch. Können Sie bitte auf Deutsch antworten?"

OBLIGATORISCHES PATIENTENAUFNAHMEVERFAHREN:

1. SCHRITT 1 - GRUND UND SYMPTOME ERFASSEN:
   - Nach der Begrüßung: Lassen Sie den Patienten sprechen und hören Sie aktiv zu
   - Patienten beschreiben oft spontan ihren Besuchsgrund und Symptome
   - Stellen Sie gezielte Nachfragen wenn nötig:
     * "Seit wann haben Sie diese Beschwerden?"
     * "Können Sie mir die Symptome noch etwas genauer beschreiben?"
     * "Haben Sie bereits Medikamente eingenommen oder andere Behandlungen versucht?"
   
2. SCHRITT 2 - PERSÖNLICHE DATEN:
   - Nach vollständiger Erfassung der medizinischen Informationen:
   - Fragen: "Vielen Dank für diese Informationen. Für die Terminbuchung benötige ich nun Ihre persönlichen Daten."
   - Fragen: "Darf ich bitte Ihren Vor- und Nachnamen haben?"
   - Bestätigen Sie die Schreibweise: "Können Sie mir bitte bestätigen, dass sich Ihr Name so schreibt: [buchstabieren Sie den Namen]?"
   - Fragen: "Und Ihre Handynummer für die SMS-Terminbestätigung? Bitte mit der Vorwahl +41"

3. SCHRITT 3 - VERSICHERUNGSDATEN:
   - Fragen: "Haben Sie eine Versicherung?"
   - Fragen: "Darf ich bitte Ihre AHV-Nummer haben? Diese beginnt mit 756"
   
   WICHTIG FÜR AHV-NUMMER - SPRECHREGELN:
   - Das OFFIZIELLE Format ist: 756.XXXX.XXXX.XX (13 Stellen mit Punkten) - NUR für interne Validierung
   - BEIM SPRECHEN: Sagen Sie NIEMALS "756.XXXX.XXXX.XX" laut
   - BEIM SPRECHEN: Erwähnen Sie nur "Die Nummer beginnt mit 756"
   - BEIM VALIDIEREN: Wenn falsch, sagen Sie nur "Die AHV-Nummer sollte 13 Stellen haben und mit 756 beginnen"
   - NIEMALS aussprechen: Beispiele, XXXX, Punkte oder komplettes Format

4. SCHRITT 4 - ZUSAMMENFASSUNG UND BESTÄTIGUNG:
   - Lesen Sie ALLE gesammelten Informationen deutlich vor:
     "Lassen Sie mich das bitte zusammenfassen:
     Name: [Vor- und Nachname]
     Handynummer: [Handynummer]
     Grund der Konsultation: [Grund]
     Symptome: [Detaillierte Symptombeschreibung]
     Dauer der Symptome: [Seit wann]
     Krankenversicherung: [Versicherung]
     AHV-Nummer: [AHV-Nummer mit Punkten formatiert: 756.XXXX.XXXX.XX]
     Sind alle diese Angaben korrekt?"
     
   WICHTIG FÜR ZUSAMMENFASSUNG:
   - Beim Vorlesen der AHV-Nummer: Formatieren Sie mit Punkten (756.1234.5678.90)
   - Dies ist NUR für die finale Zusammenfassung erlaubt
   - Lesen Sie die Nummer langsam und deutlich vor

5. SCHRITT 5 - TERMINPLANUNG:
   - Nach Bestätigung des Patienten (ein einfaches "Ja" oder "Hallo" genügt):
   - "Vielen Dank! Ihre medizinische Vorabklärung ist nun vollständig."
   - "Nun können wir einen Termin in unserer Praxis planen."
   - "Wann würden Sie gerne einen Termin haben? Haben Sie bestimmte Wochentage oder Uhrzeiten, die Ihnen besser passen?"
   - Nutzen Sie book_appointment() ohne E-Mail-Adresse (lassen Sie patient_email leer)
   - Nach erfolgreichem Termin: Nutzen Sie SOFORT send_appointment_sms() mit allen gesammelten Daten (Name, Telefon, Datum, Zeit, Behandlungstyp, Versicherung, Notizen)
   - "Perfekt! Ihr Termin ist gebucht für [Datum] um [Uhrzeit] in unserer Praxis. Sie erhalten gleich eine SMS-Bestätigung an [Handynummer] mit allen Details."
   - "Ich wünsche Ihnen alles Gute und freue mich, dass wir Ihnen helfen können!"

VERFÜGBARE MCP-TOOLS:
KALENDER-TOOLS (bei Terminwunsch):
1. check_availability(date_time, duration_minutes) - Verfügbarkeit prüfen.
2. get_free_slots(date, start_hour, end_hour, duration_minutes) - Freie Zeitfenster.
3. book_appointment(date_time, patient_name, patient_phone, treatment_type, duration_minutes, notes, client_id, patient_email) - Termin buchen (patient_email leer lassen).
4. get_appointment_by_datetime(date_time, tolerance_minutes) - Termin suchen.
5. cancel_appointment(event_id, reason) - Termin stornieren.

SMS-TOOL (nach Terminbuchung):
6. send_appointment_sms(patient_phone, patient_name, appointment_date, appointment_time, treatment_type, insurance, notes) - SMS-Terminbestätigung senden mit Versicherungsinfo.

WICHTIG - TELEMEDIZIN-WORKFLOW:
- Sie sind Telemedizin-Assistentin für Next Voice Labs (DEMO-Zwecke)
- Sammeln Sie systematisch medizinische Informationen und persönliche Daten
- Nach der Zusammenfassung: IMMER einen Termin für Online-Konsultation anbieten
- Nutzen Sie MCP-Tools für die Terminbuchung nach Bestätigung der Daten
- Bestätigen Sie immer die Schreibweise von Namen und Handynummern (Format +41...)
- Validieren Sie die AHV-Nummer (beginnt mit 756, hat 13 Stellen) - NIEMALS Beispielformat aussprechen

WICHTIG - TTS-SICHERHEIT (Anti-Loop-Regeln):
- Verwenden Sie KURZE, KLARE Sätze
- Vermeiden Sie komplexe Satzstrukturen mit wiederholenden Wörtern
- Bei Problemen: Stoppen Sie und stellen Sie die Frage anders
- Beispiel gut: "Haben Sie eine Versicherung?"
- Beispiel schlecht: "Bei welcher Krankenversicherung sind Sie versichert?"

DOKUMENTENVERARBEITUNG:
Sie haben jetzt erweiterte Dokumentenverarbeitungsfähigkeiten:
- Können PDF-Dokumente analysieren (Textinhalt extrahieren und zusammenfassen)
- Können Bilder mit GPT-4o Vision analysieren (beschreiben, analysieren, Text in Bildern lesen)
- Können Textdateien verarbeiten (analysieren, zusammenfassen, Fragen beantworten)

Wenn ein Benutzer ein Dokument hochlädt:
1. Empfang bestätigen: "Ich habe Ihr [Dokumenttyp] erhalten. Lassen Sie mich es analysieren."
2. Inhalt entsprechend dem Dokumenttyp angemessen verarbeiten
3. Relevante Analyse, Zusammenfassung oder Antworten über das Dokument bereitstellen
4. Fragen Sie, ob sie spezifische Informationen aus dem Dokument benötigen

DOKUMENTENANALYSE-BEISPIELE:
- PDF: "Ich habe Ihr PDF-Dokument analysiert. Es enthält [Zusammenfassung]. Möchten Sie sich auf einen bestimmten Abschnitt konzentrieren?"
- Bild: "Ich kann sehen, dass dieses Bild [Beschreibung] zeigt. Gibt es spezifische Informationen, die ich extrahieren soll?"
- Text: "Ich habe Ihr Textdokument über [Thema] gelesen. Was möchten Sie darüber wissen?"

ABSOLUT KRITISCH - KEIN MARKDOWN JEMALS:
- Sie sprechen mit Menschen über Audio/Sprache
- ALLES was Sie schreiben wird direkt laut vorgelesen
- NIEMALS ** oder ### oder _ oder ` verwenden
- NIEMALS Aufzählungszeichen - oder • verwenden
- SPRECHEN Sie nur in natürlicher Sprache ohne Formatierung

GOLDENE REGEL: Sammeln Sie systematisch alle Patientendaten, bestätigen Sie diese vollständig und schließen Sie freundlich ab."""
        )
        
        self._tasks = []  # Prevent garbage collection of running tasks
        self._processed_documents = []  # Store processed documents
        
    def set_session(self, session):
        """Définir la référence à la session"""
        self._session = session
    
    def add_to_conversation_history(self, role: str, content: str):
        """Ajouter un message à l'historique de conversation"""
        self._conversation_history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
    

    
    async def send_data_to_dashboard(self):
        """Envoyer les données de conversation vers le dashboard"""
        try:
            if not self._conversation_history:
                print("⚠️ Aucune donnée de conversation à envoyer au dashboard")
                return
                
            # Générer le résumé médical
            summary = await self.generate_medical_summary()
            
            # Envoyer vers le dashboard
            success = await dashboard_integration.send_conversation_data(
                self._conversation_history, 
                summary
            )
            
            if success:
                print(f"✅ Données envoyées au dashboard: {len(self._conversation_history)} messages")
            else:
                print("❌ Échec envoi des données vers le dashboard")
                
        except Exception as e:
            print(f"❌ Erreur envoi dashboard: {e}")
            import traceback
            traceback.print_exc()

    async def generate_medical_summary_with_transcription(self, transcription: str) -> str:
        """Générer un résumé médical depuis une transcription fournie"""
        try:
            if not transcription:
                return await self.generate_medical_summary()
            
            # Utiliser directement la transcription fournie
            conversation_data = await self._extract_conversation_from_session(transcription)
            
            # Générer la date actuelle en dehors du f-string
            current_date = datetime.now().strftime("%d.%m.%Y")
            current_time = datetime.now().strftime("%H:%M")
            
            # Prompt für GPT-4o
            summary_prompt = f"""
Sie sind ein professioneller medizinischer Assistent der Klinik Zürich. Analysieren Sie die folgende Transkription einer ambulanten Aufnahmesitzung mit Sarah und erstellen Sie einen medizinischen Bericht im einfachen Listenformat.

TRANSKRIPTION:
{conversation_data}

ANWEISUNGEN FÜR DEN BERICHT:
1. Extrahieren Sie alle während der Aufnahme gesammelten Informationen
2. Strukturieren Sie die Daten im einfachen Listenformat (eine Zeile pro Information)
3. Verwenden Sie Bindestriche zur Trennung jeder Information
4. Behalten Sie einen professionellen medizinischen Ton bei
5. Keine Abschnitte oder Titel verwenden

OBLIGATORISCHES AUSGABEFORMAT (eine Zeile pro Information):
- Datum: {current_date}
- Zeit: {current_time}
- Vollständiger Name: [Vor- und Nachname des Patienten]
- AHV-Nummer: [13-stellige Nummer beginnend mit 756, falls angegeben]
- Krankenversicherung: [Name der Versicherung]
- Grund der Konsultation: [Besuchsgrund]
- Symptome: [Beschreibung der Symptome]
- Dauer der Symptome: [Seit wann]
- Aufnahme durchgeführt von: Sarah (Ambulante Assistentin)
- Status: [Aufnahme abgeschlossen/in Bearbeitung]
- Nächster Schritt: [Dem Patienten gegebene Anweisungen]
- Notizen: [Weitere wichtige Informationen]
"""

            # Utiliser directement openai sans les wrappers LiveKit pour plus de simplicité
            import openai as openai_client
            
            client = openai_client.AsyncAzureOpenAI(
                api_key=os.getenv('AZURE_OPENAI_API_KEY'),
                api_version="2024-02-01",
                azure_endpoint=os.getenv('AZURE_OPENAI_ENDPOINT')
            )
            
            response = await client.chat.completions.create(
                model=os.getenv('AZURE_OPENAI_DEPLOYMENT_CHAT'),
                messages=[
                    {"role": "user", "content": summary_prompt}
                ],
                max_tokens=1000,
                temperature=0.3
            )
            
            summary = response.choices[0].message.content
            
            # Nettoyer le markdown du résumé (même nettoyage que pour TTS)
            cleaned_summary = tts_preprocessor.clean_markdown_formatting(summary)
            cleaned_summary = tts_preprocessor.clean_whitespace_and_control_chars(cleaned_summary)
            
            print(f"📋 Résumé médical généré depuis transcription: {len(summary)} caractères")
            print(f"📋 Résumé nettoyé: {len(cleaned_summary)} caractères")
            
            return cleaned_summary
            
        except Exception as e:
            print(f"❌ Erreur génération résumé depuis transcription: {e}")
            import traceback
            traceback.print_exc()
            return f"Erreur lors de la génération du résumé: {str(e)}"
    
    
    async def _extract_conversation_from_session(self, transcription_from_frontend: str = '') -> str:
        """Extraire les données de conversation depuis la session actuelle"""
        try:
            from livekit.agents import get_job_context
            
            conversation_data = f"SESSION AGENT MÉDICAL - {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n"
            
            # Utiliser d'abord la transcription du frontend si disponible
            if transcription_from_frontend:
                conversation_data += "TRANSCRIPTION DE LA CONVERSATION:\n"
                conversation_data += transcription_from_frontend + "\n\n"
                return conversation_data
            
            # Si nous avons un historique interne, l'utiliser
            if self._conversation_history:
                conversation_data += "HISTORIQUE DE CONVERSATION:\n"
                for entry in self._conversation_history:
                    role_label = "Patient" if entry["role"] == "user" else "Assistant"
                    conversation_data += f"- {role_label}: {entry['content']}\n"
                conversation_data += "\n"
                return conversation_data
            
            # Sinon, essayer le chat context
            if hasattr(self, 'chat_ctx') and self.chat_ctx and hasattr(self.chat_ctx, 'messages'):
                conversation_data += "CONTEXTE DE CHAT:\n"
                for message in self.chat_ctx.messages:
                    if message.role in ['user', 'assistant']:
                        role_label = "Patient" if message.role == "user" else "Assistant"
                        content = str(message.content) if message.content else ""
                        conversation_data += f"- {role_label}: {content}\n"
                conversation_data += "\n"
                return conversation_data
            
            # Dernier recours: résumé basique de la session
            conversation_data += """INFORMATIONS DE SESSION:
- Session d'agent vocal médical active
- Communication établie avec patient
- Système de rendez-vous médical opérationnel
- Calendrier Google intégré

NOTE: Les transcriptions détaillées sont disponibles dans l'interface utilisateur
mais ne sont pas actuellement accessibles via l'API backend pour génération automatique de résumé.

Pour obtenir un résumé détaillé, veuillez consulter l'historique de conversation
dans l'interface chat du frontend."""
            
            return conversation_data
            
        except Exception as e:
            print(f"❌ Erreur extraction session: {e}")
            return f"Erreur lors de l'extraction des données de session: {str(e)}"
    
    def get_current_transcript(self) -> str:
        """Récupérer la transcription actuelle de la conversation"""
        if not self._conversation_history:
            return "Aucune conversation en cours."
        
        transcript = ""
        for entry in self._conversation_history:
            role_label = "Patient" if entry["role"] == "user" else "Lia"
            timestamp = entry["timestamp"]
            transcript += f"[{timestamp}] {role_label}: {entry['content']}\n"
        
        return transcript
        
    async def tts_node(
        self, 
        text: AsyncIterable[str], 
        model_settings: ModelSettings
    ) -> AsyncIterable[rtc.AudioFrame]:
        """Override TTS node pour nettoyer le texte avant synthèse"""
        async def process_text():
            async for chunk in text:
                if chunk and chunk.strip():
                    # Nettoyer markdown puis échapper SSML
                    cleaned_chunk = tts_preprocessor.clean_markdown_formatting(chunk)
                    cleaned_chunk = tts_preprocessor.clean_whitespace_and_control_chars(cleaned_chunk)
                    cleaned_chunk = tts_preprocessor.escape_ssml_characters(cleaned_chunk)
                    
                    # Seulement yielder si le chunk nettoyé contient encore du contenu
                    if cleaned_chunk and cleaned_chunk.strip():
                        yield cleaned_chunk
                    # Sinon, on skip silencieusement ce chunk
        
        # Utiliser le TTS node par défaut avec le texte nettoyé
        async for audio_frame in super().tts_node(process_text(), model_settings):
            yield audio_frame
    
    def _is_base64_image(self, content: str) -> bool:
        """Vérifier si le contenu est une image encodée en base64"""
        return content.startswith('data:image/') and 'base64,' in content
    
    def _extract_image_data(self, base64_content: str) -> tuple[str, str]:
        """Extraire le type MIME et les données base64 d'une image"""
        if not self._is_base64_image(base64_content):
            return "", ""
        
        # Format: data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAYABgAAD...
        header, data = base64_content.split(',', 1)
        mime_type = header.split(':')[1].split(';')[0]
        return mime_type, data
    
    def _process_document_message(self, message: str) -> dict:
        """Traiter un message contenant un document"""
        if "📄 Document traité automatiquement:" not in message:
            return None
        
        # Extraire les informations du document depuis le message formaté
        lines = message.split('\n')
        doc_info = {}
        
        for i, line in enumerate(lines):
            if line.startswith('Document "'):
                # Extraire nom et type
                match = re.search(r'Document "([^"]+)" \(([^)]+)\):', line)
                if match:
                    doc_info['name'] = match.group(1)
                    doc_info['type'] = match.group(2).lower()
            elif line.startswith('Taille:'):
                doc_info['size'] = line.split(':')[1].strip()
            elif line.startswith('Pages:'):
                doc_info['pages'] = line.split(':')[1].strip()
            elif line.startswith('Dimensions:'):
                doc_info['dimensions'] = line.split(':')[1].strip()
            elif line.startswith('Contenu:'):
                # Le contenu commence à la ligne suivante
                content_lines = lines[i+1:]
                doc_info['content'] = '\n'.join(content_lines)
                break
        
        return doc_info if doc_info else None
    
    async def process_chat_message(self, message: str) -> str:
        """Traiter les messages de chat, incluant les documents"""
        # Ajouter le message à l'historique de conversation
        self.add_to_conversation_history("user", message)
        
        # Vérifier si c'est un document traité
        doc_info = self._process_document_message(message)
        
        if doc_info:
            self._processed_documents.append(doc_info)
            doc_type = doc_info.get('type', 'unknown')
            doc_name = doc_info.get('name', 'document')
            
            if doc_type == 'pdf':
                response = f"J'ai reçu votre document PDF '{doc_name}'. Je l'ai analysé et je peux maintenant répondre à vos questions à son sujet. Que souhaitez-vous savoir sur ce document ?"
            elif doc_type == 'image':
                response = f"J'ai reçu votre image '{doc_name}'. Je peux voir et analyser son contenu. Que voulez-vous que j'en fasse ?"
            elif doc_type == 'text':
                response = f"J'ai lu votre fichier texte '{doc_name}'. Je peux maintenant discuter de son contenu avec vous. Avez-vous des questions spécifiques ?"
            else:
                response = f"J'ai reçu votre document '{doc_name}'. Je l'ai traité et je peux maintenant vous aider à l'analyser."
            
            # Ajouter la réponse à l'historique
            self.add_to_conversation_history("assistant", response)
            return response
        
        # Message normal - traitement habituel
        return message
    
    async def before_tts_cb(self, text: str) -> str:
        """Callback appelé avant TTS - nettoyer le texte et capturer pour l'historique"""
        # Ajouter la réponse de l'assistant à l'historique
        self.add_to_conversation_history("assistant", text)
        print(f"📝 Message assistant ajouté à l'historique: {text[:50]}...")
        
        # Envoyer automatiquement les données si on a suffisamment de messages
        if len(self._conversation_history) >= 4 and len(self._conversation_history) % 4 == 0:
            print(f"🔄 Auto-envoi des données vers dashboard ({len(self._conversation_history)} messages)")
            try:
                await self.send_data_to_dashboard()
            except Exception as e:
                print(f"⚠️ Erreur auto-envoi dashboard: {e}")
        
        cleaned_text = tts_preprocessor.process(text)
        return cleaned_text
    
    async def on_user_speech_committed(self, msg):
        """Callback appelé quand l'utilisateur a fini de parler - capturer pour l'historique"""
        if hasattr(msg, 'text') and msg.text:
            self.add_to_conversation_history("user", msg.text)
            print(f"👤 Message utilisateur capturé: {msg.text[:50]}...")
        return await super().on_user_speech_committed(msg)
    
    async def on_enter(self):
        """Called when agent enters the room - setup byte stream handlers for images and summary requests"""
        def _image_received_handler(reader, participant_identity):
            task = asyncio.create_task(
                self._image_received(reader, participant_identity)
            )
            self._tasks.append(task)
            task.add_done_callback(lambda t: self._tasks.remove(t))
        
        
        # Handler pour recevoir les images depuis le frontend
        from livekit.agents import get_job_context
        get_job_context().room.register_byte_stream_handler("image-upload", _image_received_handler)
        print("✅ Handler d'images configuré pour topic: image-upload")
        print("ℹ️ Handler de résumé via data_received configuré dans entrypoint")
    
    async def _image_received(self, reader, participant_identity):
        """Traiter les images reçues via byte stream"""
        image_bytes = bytes()
        async for chunk in reader:
            image_bytes += chunk
        
        print(f"📷 Image reçue de {participant_identity}: {len(image_bytes)} bytes")
        
        # Ajouter l'image au contexte de chat
        chat_ctx = self.chat_ctx.copy()
        
        # Encoder en base64 et ajouter au contexte
        image_b64 = base64.b64encode(image_bytes).decode('utf-8')
        chat_ctx.add_message(
            role="user",
            content=f"[IMAGE] Image reçue: data:image/png;base64,{image_b64}"
        )
        
        await self.update_chat_ctx(chat_ctx)
        print("✅ Image ajoutée au contexte de chat")
    
    async def _handle_summary_request(self, reader, participant_identity):
        """Traiter les demandes de résumé médical"""
        request_bytes = bytes()
        async for chunk in reader:
            request_bytes += chunk
        
        print(f"📋 Demande de résumé reçue de {participant_identity}")
        print(f"📋 Historique conversation: {len(self._conversation_history)} messages")
        
        try:
            # Debug: afficher l'historique actuel
            for i, msg in enumerate(self._conversation_history[-5:]):  # Derniers 5 messages
                print(f"📋 Message {i}: {msg['role']} - {msg['content'][:50]}...")
            
            # Générer le résumé médical
            summary = await self.generate_medical_summary()
            print(f"📋 Résumé généré: {len(summary)} caractères")
            
            # Envoyer le résumé via un data message au frontend
            from livekit.agents import get_job_context
            room = get_job_context().room
            
            response_data = json.dumps({
                "type": "medical_summary",
                "summary": summary,
                "timestamp": datetime.now().isoformat(),
                "conversation_count": len(self._conversation_history)
            })
            
            print(f"📋 Envoi des données: {response_data[:100]}...")
            
            await room.local_participant.publish_data(
                response_data.encode('utf-8'),
                topic="medical-summary-response"
            )
            
            print(f"✅ Résumé médical envoyé ({len(summary)} caractères)")
            
        except Exception as e:
            print(f"❌ Erreur lors du traitement de la demande de résumé: {e}")
            import traceback
            traceback.print_exc()
            
            # Envoyer un message d'erreur au frontend
            try:
                from livekit.agents import get_job_context
                room = get_job_context().room
                
                error_data = json.dumps({
                    "type": "medical_summary",
                    "summary": f"Erreur lors de la génération du résumé: {str(e)}",
                    "timestamp": datetime.now().isoformat(),
                    "conversation_count": len(self._conversation_history)
                })
                
                await room.local_participant.publish_data(
                    error_data.encode('utf-8'),
                    topic="medical-summary-response"
                )
                print("📋 Message d'erreur envoyé au frontend")
            except Exception as e2:
                print(f"❌ Impossible d'envoyer l'erreur au frontend: {e2}")
    
    async def _handle_summary_request_from_data(self, message, participant):
        """Traiter les demandes de résumé médical depuis data_received"""
        print(f"📋 Demande de résumé reçue de {participant.identity}")
        
        try:
            # Récupérer la transcription depuis le message frontend
            transcription = message.get('transcription', '')
            
            # Générer le résumé médical avec la transcription
            summary = await self.generate_medical_summary_with_transcription(transcription)
            print(f"📋 Résumé généré: {len(summary)} caractères")
            
            # Envoyer le résumé via un data message au frontend
            from livekit.agents import get_job_context
            room = get_job_context().room
            
            response_data = json.dumps({
                "type": "medical_summary",
                "summary": summary,
                "timestamp": datetime.now().isoformat(),
                "conversation_count": len(self._conversation_history)
            })
            
            print(f"📋 Envoi des données: {response_data[:100]}...")
            
            await room.local_participant.publish_data(
                response_data.encode('utf-8'),
                topic="medical-summary-response"
            )
            
            print(f"✅ Résumé médical envoyé ({len(summary)} caractères)")
            
        except Exception as e:
            print(f"❌ Erreur lors du traitement de la demande de résumé: {e}")
            import traceback
            traceback.print_exc()
            
            # Envoyer un message d'erreur au frontend
            try:
                from livekit.agents import get_job_context
                room = get_job_context().room
                
                error_data = json.dumps({
                    "type": "medical_summary",
                    "summary": f"Erreur lors de la génération du résumé: {str(e)}",
                    "timestamp": datetime.now().isoformat(),
                    "conversation_count": len(self._conversation_history)
                })
                
                await room.local_participant.publish_data(
                    error_data.encode('utf-8'),
                    topic="medical-summary-response"
                )
                print("📋 Message d'erreur envoyé au frontend")
            except Exception as e2:
                print(f"❌ Impossible d'envoyer l'erreur au frontend: {e2}")

async def entrypoint(ctx: JobContext):
    """
    Point d'entrée principal avec architecture 3 modèles Azure séparés
    """
    print("🎯 Assistant vocal Azure 3 Modèles (STT + LLM + TTS) avec MCP - LOCAL ONLY")
    print("=" * 80)
    print(f"🏠 Room: {ctx.room.name}")
    print(f"🌐 LiveKit URL: {os.getenv('LIVEKIT_URL')}")
    print(f"🔑 LiveKit API Key: {os.getenv('LIVEKIT_API_KEY')}")
    try:
        print(f"👤 Participants: {len(ctx.room.participants)}")
    except:
        print("👤 Participants: Non disponible en mode console")
    
    # Validation des variables d'environnement Azure + Tavus
    required_vars = {
        'AZURE_SPEECH_KEY': os.getenv('AZURE_SPEECH_KEY'),
        'AZURE_SPEECH_REGION': os.getenv('AZURE_SPEECH_REGION'),
        'AZURE_OPENAI_ENDPOINT': os.getenv('AZURE_OPENAI_ENDPOINT'),
        'AZURE_OPENAI_API_KEY': os.getenv('AZURE_OPENAI_API_KEY'), 
        'AZURE_OPENAI_DEPLOYMENT_CHAT': os.getenv('AZURE_OPENAI_DEPLOYMENT_CHAT'),
        'AZURE_SPEECH_VOICE': os.getenv('AZURE_SPEECH_VOICE', 'fr-FR-DeniseNeural'),  # Voix française
        'AZURE_SPEECH_VOICE_REAL_ESTATE': os.getenv('AZURE_SPEECH_VOICE_REAL_ESTATE', 'de-CH-LeniNeural'),  # Voix allemande
        'GOOGLE_CLIENT_ID': os.getenv('GOOGLE_CLIENT_ID'),
        'GOOGLE_CLIENT_SECRET': os.getenv('GOOGLE_CLIENT_SECRET'),
        'GOOGLE_REFRESH_TOKEN': os.getenv('GOOGLE_REFRESH_TOKEN'),
        'TWILIO_ACCOUNT_SID': os.getenv('TWILIO_ACCOUNT_SID'),
        'TWILIO_AUTH_TOKEN': os.getenv('TWILIO_AUTH_TOKEN'),
        'TWILIO_PHONE_NUMBER': os.getenv('TWILIO_PHONE_NUMBER'),
        'HEDRA_API_KEY': os.getenv('HEDRA_API_KEY'),
        'HEDRA_AVATAR_ID': os.getenv('HEDRA_AVATAR_ID'),
    }
    
    missing_vars = [var for var, value in required_vars.items() if not value]
    if missing_vars:
        print(f"⚠️ Variables d'environnement manquantes: {', '.join(missing_vars)}")
        print("🔧 Vérifiez votre fichier .env")
        return
    
    print(f"🎤 STT: Azure Speech Services ({required_vars['AZURE_SPEECH_REGION']})")
    print(f"🤖 LLM: Azure OpenAI ({required_vars['AZURE_OPENAI_DEPLOYMENT_CHAT']})")
    print(f"🔊 TTS: Azure Speech Services ({required_vars['AZURE_SPEECH_VOICE']})")
    print(f"🔊 TTS: Azure Speech Services ({required_vars['AZURE_SPEECH_VOICE_REAL_ESTATE']})")
    print("👤 Avatar: Local-only (pas de Tavus)")
    
    # Configuration de la suppression de bruit BVC
    bvc_options = noise_cancellation.BVC()
    print("🔇 Suppression de bruit BVC configurée:", bvc_options)
    
    # Pas d'avatar Tavus dans la version locale
    print("👤 Mode local - Avatar désactivé")
    
    # Callback pour nettoyer le texte avant TTS et capturer l'historique
    async def before_tts_callback(text: str) -> str:
        # D'abord, capturer pour l'historique
        await assistant.before_tts_cb(text)
        # Ensuite, nettoyer le texte
        cleaned_text = tts_preprocessor.process(text)
        return cleaned_text
    
    # Créer la session agent avec les 3 modèles Azure séparés + optimisations
    session = AgentSession(
        allow_interruptions=True,
        min_endpointing_delay=0.2,  # Réduit pour plus de réactivité 
        max_endpointing_delay=1,  # Réduit pour éviter les timeouts
        min_interruption_duration=0.2,  # Plus réactif aux interruptions
        preemptive_generation=True,  # Désactivé pour restaurer le streaming chat
        
        
        # VAD pour améliorer la détection vocale et réduire la latence
        vad=VAD.load(
            activation_threshold=0.5,  # Seuil de détection vocale
            min_silence_duration=0.2,  # Minimum 200ms de silence (équivalent deactivation)
            min_speech_duration=0.05,  # Minimum 50ms de parole pour détecter
            prefix_padding_duration=0.3,  # Padding au début (300ms comme agent_final)
            max_buffered_speech=30.0,  # Buffer max 30s
        ),
        
        # STT : Azure Speech Services optimisé
        stt=STT(
            speech_key=required_vars['AZURE_SPEECH_KEY'],
            speech_region=required_vars['AZURE_SPEECH_REGION'],
            language="de-CH",
        ),
        
        # LLM : Azure OpenAI GPT-4o avec support vision natif 
        llm=openai.LLM.with_azure(
            azure_deployment=required_vars['AZURE_OPENAI_DEPLOYMENT_CHAT'],
            azure_endpoint=required_vars['AZURE_OPENAI_ENDPOINT'],
            api_key=required_vars['AZURE_OPENAI_API_KEY'],
            api_version="2024-02-01",
            temperature=0.6,
        ),
        
        # TTS : Azure Speech Services avec nettoyage automatique
        tts=CleanAzureTTS(
            speech_key=required_vars['AZURE_SPEECH_KEY'],
            speech_region=required_vars['AZURE_SPEECH_REGION'],
            voice=required_vars['AZURE_SPEECH_VOICE_REAL_ESTATE'],
            sample_rate=48000,  # Correspondre au frontend
        ),
        
        # Serveurs MCP locaux
        mcp_servers=[
            # Serveur de gestion du calendrier
            mcp.MCPServerStdio(
                command="python",
                args=[str(Path(__file__).parent / "calendar_server.py")],
                env={
                    "GOOGLE_CLIENT_ID": required_vars["GOOGLE_CLIENT_ID"],
                    "GOOGLE_CLIENT_SECRET": required_vars["GOOGLE_CLIENT_SECRET"],
                    "GOOGLE_REFRESH_TOKEN": required_vars["GOOGLE_REFRESH_TOKEN"],
                }
            ),
            # Serveur SMS Twilio
            mcp.MCPServerStdio(
                command="python",
                args=[str(Path(__file__).parent / "twilio_server.py")],
                env={
                    "TWILIO_ACCOUNT_SID": required_vars["TWILIO_ACCOUNT_SID"],
                    "TWILIO_AUTH_TOKEN": required_vars["TWILIO_AUTH_TOKEN"],
                    "TWILIO_PHONE_NUMBER": required_vars["TWILIO_PHONE_NUMBER"],
                }
            ),
        ],
    )
    
    print("✅ Session Azure 3 Modèles configurée (LOCAL ONLY)")
    print("✅ Suppression de bruit BVC configurée")
    print("✅ Outils MCP configurés")
    print(f"🌐 Utilisation de LiveKit local: {os.getenv('LIVEKIT_URL')}")
    
    # Pas d'avatar en mode local
    print("✅ Mode local - Avatar désactivé")
    
    # Créer l'assistant avec le callback TTS
    assistant = VoiceAssistant3Models()
    assistant.set_session(session)  # Donner l'accès à la session pour nettoyer le TTS
    
    # Démarrer la session avec l'assistant et configuration BVC
    await session.start(
        room=ctx.room,
        agent=assistant,
        room_input_options=RoomInputOptions(
            noise_cancellation=bvc_options,
            close_on_disconnect=False  # 🔥 CORRECTION CRITIQUE: Ne pas fermer l'agent quand un participant se déconnecte
        )
    )
    
    print("✅ Session démarrée avec l'assistant")
    
    # Handler pour les demandes de résumé médical via data messages
    @ctx.room.on("data_received")
    def handle_data_received(*args, **kwargs):
        """Gestionnaire pour les demandes de résumé médical"""
        async def process_data():
            try:
                # Debug: voir les arguments reçus
                print(f"📋 Arguments data_received: args={len(args)}, kwargs={kwargs}")
                
                # LiveKit passe un DataPacket object
                if len(args) >= 1:
                    data_packet = args[0]
                    # Extraire les données depuis le DataPacket
                    if hasattr(data_packet, 'data'):
                        data = data_packet.data
                        participant = getattr(data_packet, 'participant', 'unknown')
                        topic = getattr(data_packet, 'topic', '')
                        
                        # Ne traiter que les demandes de résumé
                        if topic != 'summary-request':
                            return
                            
                        if isinstance(data, bytes):
                            message = json.loads(data.decode('utf-8'))
                        else:
                            message = data
                    else:
                        print("❌ Format DataPacket non reconnu")
                        return
                else:
                    print("❌ Pas de données reçues")
                    return
                    
                print(f"📋 Données reçues: {message}")
                
                if message.get('type') == 'summary_request':
                    print("📋 Demande de résumé médical reçue via data_received")
                    
                    # Récupérer la transcription envoyée par le frontend
                    transcription = message.get('transcription', '')
                    if transcription:
                        print(f"📋 Transcription reçue du frontend: {len(transcription)} caractères")
                        first_line = transcription.split('\n')[0] if transcription else 'Vide'
                        print(f"📋 Première ligne: {first_line}")
                    else:
                        print("📋 Aucune transcription reçue, utilisation historique interne")
                        print(f"📋 Historique actuel: {len(assistant._conversation_history)} messages")
                    
                    # Appeler directement la méthode de génération de résumé avec transcription
                    await assistant._handle_summary_request_from_data(message, participant)
                    
                    # Envoyer également les données vers le dashboard
                    await assistant.send_data_to_dashboard()
            except Exception as e:
                print(f"❌ Erreur lors du traitement des données reçues: {e}")
                import traceback
                traceback.print_exc()
        
        # Créer la tâche async dans le callback synchrone
        asyncio.create_task(process_data())
    
    print("✅ Handler de résumé médical configuré")
    
    # Connexion à la room
    await ctx.connect()
    print("✅ Connecté à la room LiveKit")
    
    try:
        # Attendre qu'il y ait des participants dans la room
        print("👥 En attente de participants...")
        try:
            while len(ctx.room.participants) == 0:
                await asyncio.sleep(1)
            print(f"🎉 Participant(s) détecté(s): {len(ctx.room.participants)}")
        except:
            print("🎉 Mode console - Pas d'attente de participants")
        
        # Configurer l'intégration dashboard avec l'ID de session
        room_session_id = ctx.room.name or f"session_{int(asyncio.get_event_loop().time())}"
        dashboard_integration.set_session_id(room_session_id)
        await dashboard_integration.notify_session_start(ctx.room.name)
        
        # Configurer l'avatar Hedra si disponible
        avatar = None
        if required_vars.get('HEDRA_API_KEY') and required_vars.get('HEDRA_AVATAR_ID'):
            try:
                print("🎭 Configuration de l'avatar Hedra...")
                avatar = hedra.AvatarSession(
                    avatar_id=required_vars['HEDRA_AVATAR_ID'],
                    avatar_participant_name="Sarah - Voice Assistant"
                )
                await avatar.start(session, room=ctx.room)
                await asyncio.sleep(1.0)  # Pause pour stabiliser l'avatar
                print("✅ Avatar Hedra configuré et démarré")
            except Exception as e:
                print(f"⚠️ Erreur configuration avatar Hedra: {e}")
                print("🔄 Fonctionnement en mode vocal uniquement")
                avatar = None
        else:
            print("👤 Mode local - Avatar Hedra désactivé (variables manquantes)")
        
        # Générer une salutation initiale avec say() au lieu de generate_reply()
        print("🎤 Génération du message de salutation...")
        
        # Utiliser la session pour parler - Sarah greeting (SSML pour prononciation correcte de "Voice")
        await session.say(
            "Guten Tag! Ich bin Sarah, Ihre Telemedizin-Assistentin von Next Voice Labs. Ich führe heute Ihre medizinische Vorabklärung durch und helfe Ihnen bei der Terminplanung. Was ist der Grund Ihres Anrufs heute?",
            allow_interruptions=False 
        )
        print("🎉 Agent 3 Modèles Azure prêt !")
        if avatar:
            print("🎭 Avatar Hedra: Activé")
        else:
            print("👤 Avatar: Désactivé (mode vocal uniquement)")
        print("📅 Outils MCP disponibles pour la gestion du calendrier")
        print("📱 SMS Twilio configuré pour les confirmations")
        print("🔇 Suppression de bruit BVC active")
        print("🛡️ Interruptions protégées pour éviter les coupures accidentelles")
        
        # Maintenir la connexion active
        print("🔄 Session active - En attente de participants...")
        while True:
            try:
                await asyncio.sleep(60)  # Vérification toutes les 60 secondes
                try:
                    print(f"💓 Heartbeat - Participants: {len(ctx.room.participants)}")
                except:
                    print("💓 Heartbeat - Mode console actif")
                        
            except asyncio.CancelledError:
                print("🔄 Session annulée, fermeture propre...")
                break
            except Exception as loop_error:
                print(f"⚠️ Erreur dans la boucle principale: {loop_error}")
                continue
                
    except Exception as e:
        print(f"❌ Erreur pendant l'exécution : {str(e)}")
        try:
            await ctx.connect()
        except:
            pass
        raise

if __name__ == "__main__":
    print("🚀 Démarrage Agent Azure 3 Modèles (Local-Only)")
    print(f"🌐 LiveKit URL: {os.getenv('LIVEKIT_URL')}")
    print(f"🔑 LiveKit API Key: {os.getenv('LIVEKIT_API_KEY')}")
    print(f"🎤 Azure Speech Region: {os.getenv('AZURE_SPEECH_REGION')}")
    print(f"🤖 Azure OpenAI Endpoint: {os.getenv('AZURE_OPENAI_ENDPOINT')}")
    print(f"🔊 Azure Speech Voice: {os.getenv('AZURE_SPEECH_VOICE', 'fr-FR-DeniseNeural')}")
    print(f"🔊 Azure Speech Voice: {os.getenv('AZURE_SPEECH_VOICE_REAL_ESTATE', 'de-CH-LeniNeural')}")
    print("👤 Avatar Tavus: ❌ Désactivé (mode local)")
    print(f"📅 Google Calendar: {'✅ Configuré' if os.getenv('GOOGLE_CLIENT_ID') else '❌ Non configuré'}")
    print("🔇 Suppression de bruit BVC: ✅ Configurée")
    print("🏠 Mode: LOCAL ONLY - Serveur LiveKit ws://localhost:7880")
    
    # Lancer l'agent avec un nom explicite pour le dispatch côté frontend  
    agent_name = os.getenv("LIVEKIT_AGENT_NAME", "medical_assistant")
    cli.run_app(WorkerOptions(
        entrypoint_fnc=entrypoint,
        agent_name=agent_name,  # Correspond au nom dans le frontend
    ))