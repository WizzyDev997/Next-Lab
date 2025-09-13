# Intégration Ready Player Me Avatar avec LiveKit Agent

## Vue d'ensemble

Cette intégration permet d'afficher un avatar 3D Ready Player Me avec synchronisation labiale (lip-sync) en temps réel dans l'interface LiveKit Agent. L'avatar réagit à l'état de l'agent vocal et synchronise les mouvements de bouche avec l'audio TTS d'Azure Speech.

## Fonctionnalités

✅ **Avatar 3D Ready Player Me** - Rendu Three.js avec @react-three/fiber  
✅ **Synchronisation labiale** - Analyse audio en temps réel avec visemes  
✅ **États dynamiques** - Réaction aux états de l'agent (speaking, listening, thinking)  
✅ **Animations naturelles** - Respiration, clignement des yeux, mouvements subtils  
✅ **Configuration flexible** - URL d'avatar personnalisable  
✅ **Performance optimisée** - Preload des modèles, animation lissée  

## Architecture

### Composants créés

1. **`components/avatar/enhanced-avatar.tsx`** - Composant principal avatar 3D
2. **`components/avatar/ready-player-me-avatar.tsx`** - Version basique avatar RPM
3. **`hooks/useAudioAnalysis.ts`** - Analyse audio pour lip-sync avancé
4. **`components/livekit/avatar-tile.tsx`** - Intégration dans MediaTiles

### Pipeline de synchronisation

```
Audio TTS Azure → Web Audio API → Analyse FFT → Détection Visemes → Morph Targets → Avatar 3D
```

## Configuration

### app-config.ts

```typescript
export const APP_CONFIG_DEFAULTS: AppConfig = {
  // ... autres configs
  
  // Configuration Ready Player Me Avatar
  avatar: {
    enabled: true,
    url: 'https://models.readyplayer.me/68bae2d5f9c922afbf3ead86.glb',
    enableLipSync: true,
    enableCameraControls: false,
  },

  // Configuration analyse audio pour lip-sync
  audioAnalysis: {
    enabled: true,
    fftSize: 2048,
    smoothingTimeConstant: 0.3,
  },
};
```

## Utilisation

### 1. Personnaliser l'avatar

Pour utiliser votre propre avatar Ready Player Me :

```typescript
// Dans app-config.ts
avatar: {
  enabled: true,
  url: 'https://models.readyplayer.me/VOTRE_AVATAR_ID.glb',
  // ...
}
```

### 2. États de l'avatar

L'avatar réagit automatiquement aux états de l'agent LiveKit :

- **Speaking** 🗣️ - Lip-sync actif avec visemes
- **Listening** 👂 - Expression neutre d'écoute
- **Thinking** 🤔 - Expression de réflexion
- **Idle** 😊 - État de repos avec respiration

### 3. Analyse audio

L'avatar utilise deux systèmes de lip-sync :

1. **Analyse FFT temps réel** - Pour TTS streaming
2. **États agent fallback** - Animation basique basée sur l'état

## Mapping des visemes

| Phonème Azure | Viseme Ready Player Me | Description |
|---------------|------------------------|-------------|
| `aa`, `ah`    | `viseme_aa`           | Voyelle ouverte |
| `eh`, `er`    | `viseme_E`            | Voyelle fermée |
| `ih`, `iy`    | `viseme_I`            | Voyelle haute |
| `ow`, `uw`    | `viseme_O`, `viseme_U`| Voyelles arrondies |
| `b`, `p`, `m` | `viseme_PP`           | Consonnes labiales |
| `f`, `v`      | `viseme_FF`           | Consonnes labiodentales |
| `s`, `z`      | `viseme_SS`           | Sifflantes |
| `sil`         | `viseme_sil`          | Silence |

## Démarrage

### 1. Installer les dépendances

```bash
cd frontend
npm install @react-three/fiber @react-three/drei three @types/three
```

### 2. Démarrer le serveur de développement

```bash
npm run dev
```

### 3. Démarrer l'agent Python

```bash
cd ../agent-python
python agent_3models_local_only.py
```

### 4. Tester l'intégration

1. Ouvrir http://localhost:3000
2. Cliquer "Démarrer la consultation"
3. Parler à l'agent - l'avatar doit réagir et synchroniser les lèvres

## Personnalisation avancée

### Créer votre avatar Ready Player Me

1. Aller sur https://readyplayer.me/
2. Créer ou personnaliser un avatar
3. Télécharger le modèle GLB
4. Utiliser l'URL dans la configuration

### Ajuster les paramètres de lip-sync

```typescript
// Dans useAudioAnalysis.ts
const analyserNode = ctx.createAnalyser();
analyserNode.fftSize = 2048;        // Plus élevé = plus précis
analyserNode.smoothingTimeConstant = 0.3; // Plus bas = plus réactif
```

### Modifier les animations

```typescript
// Dans enhanced-avatar.tsx
const breathing = Math.sin(state.clock.elapsedTime * 2) * 0.015; // Intensité respiration
const headMovement = (audioData.volume * 0.5) * Math.sin(...);   // Mouvement tête
```

## Débogage

### Vérifier les morph targets

```javascript
// Dans la console navigateur
console.log('Morph targets disponibles:', Object.keys(nodes.Wolf3D_Head.morphTargetDictionary));
```

### Debug audio

```typescript
// Activer logs debug dans useAudioAnalysis.ts
console.log('Visemes détectés:', detectedVisemes);
console.log('Volume audio:', rms);
console.log('Fréquence dominante:', dominantFreq);
```

### Vérifier WebGL

```javascript
// Test support WebGL
const canvas = document.createElement('canvas');
const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
console.log('WebGL supporté:', !!gl);
```

## Performances

### Optimisations incluses

- **Preload GLB** - Modèle chargé en arrière-plan
- **RequestAnimationFrame** - Animation fluide 60fps
- **Lerp smoothing** - Transitions lissées des visemes
- **Morph target reset** - Évite accumulation des valeurs

### Recommandations

- Utiliser des avatars GLB < 5MB
- Tester sur différents appareils/navigateurs
- Monitorer usage GPU avec DevTools
- Activer hardware acceleration

## Troubleshooting

### Avatar ne s'affiche pas

1. Vérifier console pour erreurs WebGL
2. Tester l'URL GLB dans un autre viewer
3. Vérifier support Three.js dans le navigateur
4. Désactiver bloqueurs de contenu

### Pas de lip-sync

1. Vérifier permissions microphone
2. Tester analyse audio dans DevTools
3. Vérifier mapping des morph targets
4. Contrôler état agent LiveKit

### Performance dégradée

1. Réduire fftSize dans audioAnalysis
2. Utiliser avatar moins détaillé
3. Désactiver certaines animations
4. Optimiser rendu Three.js

## Support navigateurs

| Navigateur | Support | Notes |
|------------|---------|-------|
| Chrome 90+ | ✅ Full | Recommandé |
| Firefox 88+ | ✅ Full | Bon support |
| Safari 14+ | ⚠️ Limité | Problèmes WebGL occasionnels |
| Edge 90+ | ✅ Full | Basé sur Chromium |

## Ressources

- [Ready Player Me Developer Hub](https://docs.readyplayer.me/)
- [Three.js Documentation](https://threejs.org/docs/)
- [React Three Fiber](https://docs.pmnd.rs/react-three-fiber)
- [Web Audio API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API)
- [LiveKit Agents Documentation](https://docs.livekit.io/agents/)

## Contribution

Pour contribuer à cette intégration :

1. Fork le repository
2. Créer une branche feature
3. Tester les changements
4. Soumettre une pull request

## License

Cette intégration utilise :
- Ready Player Me (Licence commerciale)
- Three.js (MIT)
- React Three Fiber (MIT)
- LiveKit (Apache 2.0)