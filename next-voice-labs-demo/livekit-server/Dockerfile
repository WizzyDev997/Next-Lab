# LiveKit Server - Image officielle avec configuration personnalisée
FROM livekit/livekit-server:latest

# Copier notre configuration LiveKit
COPY livekit-local.yaml /etc/livekit.yaml

# Exposer les ports nécessaires - UDP multiplexing
EXPOSE 7880 7881 7882/udp

# Point d'entrée avec notre configuration
ENTRYPOINT ["livekit-server", "--config", "/etc/livekit.yaml"]