# Langage de machines à états

On souhaite définir un langage de modélisation de machines à états. Une machine à états a un nom et contient des sommets, des transitions et des événements.

Un sommet est un nœud nommé du graphe. Il peut s'agir d'un état initial, d'un état final ou d'un état ordinaire. Un état ordinaire peut déclarer une action d'entrée et une action de sortie, sous forme de texte. Un état composite est un état particulier qui contient lui-même des sous-sommets et les transitions qui les relient, ce qui permet de construire des machines hiérarchiques.

Une transition relie un sommet source à un sommet cible. Elle peut être déclenchée par un événement, peut être conditionnée par une garde (une expression textuelle) et peut exécuter une action. Les événements sont déclarés au niveau de la machine et identifiés par leur nom.
