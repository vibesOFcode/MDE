# Pipelines d'intégration et de déploiement continus

On veut modéliser la configuration de pipelines CI/CD. Un pipeline a un nom et est associé à un dépôt de code. Il est organisé en étapes ordonnées (par exemple build, test, déploiement) ; chaque étape a un nom, un numéro d'ordre et regroupe un ou plusieurs jobs.

Un job a un nom, peut s'exécuter dans une image de conteneur et définit une liste d'au moins une commande à lancer. Un job peut dépendre d'autres jobs. Il peut produire des artefacts, identifiés par un nom et un chemin, et consommer des artefacts produits par d'autres jobs.

Un pipeline est lancé par un ou plusieurs déclencheurs. Un déclencheur est d'un type donné (push, merge request, planifié ou manuel) et peut être restreint à une branche. Le pipeline définit aussi des variables, avec une clé, une valeur et un indicateur précisant si la variable est secrète.

Enfin, chaque lancement du pipeline produit une exécution, qui a un numéro, une date de début et un statut : en cours, succès, échec ou annulée.
