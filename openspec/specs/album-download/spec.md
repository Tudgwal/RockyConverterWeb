# album-download Specification

## Purpose

Permettre le téléchargement d'un album converti en ZIP sans charger l'archive entière en mémoire, quelle que soit la taille de l'album.

## Requirements

### Requirement: Téléchargement ZIP en streaming
Le système SHALL construire le ZIP de l'album dans un fichier temporaire sur disque et le transmettre en streaming. Le système MUST NOT charger le contenu complet du ZIP en mémoire.

#### Scenario: Album volumineux
- **WHEN** le propriétaire télécharge un album de 2 Go
- **THEN** la mémoire du process web n'augmente pas de la taille du ZIP
- **AND** le fichier reçu est un ZIP valide contenant toutes les images

### Requirement: Nettoyage du fichier temporaire
Le système SHALL supprimer le fichier ZIP temporaire après l'envoi, y compris si le client interrompt le téléchargement.

#### Scenario: Téléchargement interrompu
- **WHEN** le client coupe la connexion pendant le téléchargement
- **THEN** aucun fichier ZIP temporaire ne reste sur disque
