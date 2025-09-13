#!/usr/bin/env python3
"""
Test direct pour vérifier si les avatars peuvent être créés en forçant la sélection
"""
import os
import asyncio
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv('.env.local')

# Test simple: forcer un avatar spécifique via variables d'env
def test_forced_avatar(provider):
    """Test avec avatar forcé via variables d'environnement"""
    print(f"\n🧪 TEST AVATAR FORCÉ: {provider}")
    
    # Sauvegarder les valeurs actuelles
    original_enabled = os.getenv('AVATAR_ENABLED')
    original_provider = os.getenv('AVATAR_PROVIDER')
    
    try:
        # Forcer la configuration
        os.environ['AVATAR_ENABLED'] = 'true'
        os.environ['AVATAR_PROVIDER'] = provider
        
        print(f"✅ Variables forcées:")
        print(f"   AVATAR_ENABLED = {os.getenv('AVATAR_ENABLED')}")
        print(f"   AVATAR_PROVIDER = {os.getenv('AVATAR_PROVIDER')}")
        
        if provider == 'hedra':
            print(f"   HEDRA_API_KEY = {os.getenv('HEDRA_API_KEY', 'MANQUANT')[:20]}...")
            print(f"   HEDRA_AVATAR_ID = {os.getenv('HEDRA_AVATAR_ID', 'MANQUANT')}")
        elif provider == 'tavus':
            print(f"   TAVUS_API_KEY = {os.getenv('TAVUS_API_KEY', 'MANQUANT')[:20]}...")
            print(f"   TAVUS_REPLICA_ID = {os.getenv('TAVUS_REPLICA_ID', 'MANQUANT')}")
            print(f"   TAVUS_PERSONA_ID = {os.getenv('TAVUS_PERSONA_ID', 'MANQUANT')}")
            
        print(f"\n🚀 Maintenant lancez l'agent avec: python agent_hedra.py")
        print(f"   L'avatar {provider} devrait se lancer automatiquement")
        
    finally:
        # Restaurer les valeurs originales
        if original_enabled:
            os.environ['AVATAR_ENABLED'] = original_enabled
        else:
            os.environ.pop('AVATAR_ENABLED', None)
            
        if original_provider:
            os.environ['AVATAR_PROVIDER'] = original_provider
        else:
            os.environ.pop('AVATAR_PROVIDER', None)

if __name__ == "__main__":
    print("🔍 DIAGNOSTIC AVATAR - TEST DIRECT")
    print("=" * 50)
    
    # Test 1: Configuration actuelle
    print("\n1️⃣ CONFIGURATION ACTUELLE:")
    print(f"AVATAR_ENABLED = {os.getenv('AVATAR_ENABLED', 'NON_DÉFINI')}")
    print(f"AVATAR_PROVIDER = {os.getenv('AVATAR_PROVIDER', 'NON_DÉFINI')}")
    
    # Test 2: Disponibilité des configs
    print("\n2️⃣ CONFIGURATIONS DISPONIBLES:")
    hedra_ok = bool(os.getenv('HEDRA_API_KEY') and os.getenv('HEDRA_AVATAR_ID'))
    tavus_ok = bool(os.getenv('TAVUS_API_KEY') and os.getenv('TAVUS_REPLICA_ID') and os.getenv('TAVUS_PERSONA_ID'))
    
    print(f"HEDRA: {'✅ OK' if hedra_ok else '❌ MANQUANT'}")
    print(f"TAVUS: {'✅ OK' if tavus_ok else '❌ MANQUANT'}")
    
    # Proposer des tests
    print("\n3️⃣ TESTS DISPONIBLES:")
    print("Pour forcer un avatar spécifique:")
    if hedra_ok:
        print("   python test_avatar_direct.py hedra")
    if tavus_ok:
        print("   python test_avatar_direct.py tavus")
    
    # Si argument fourni, faire le test
    import sys
    if len(sys.argv) > 1:
        provider = sys.argv[1].lower()
        if provider in ['hedra', 'tavus']:
            test_forced_avatar(provider)
        else:
            print(f"❌ Provider '{provider}' non reconnu. Utilisez 'hedra' ou 'tavus'")