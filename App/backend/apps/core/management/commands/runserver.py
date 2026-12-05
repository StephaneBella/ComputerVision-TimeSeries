"""
`python manage.py runserver` écoute sur le port 8080 par défaut (8000 est réservé par Windows sur ce poste).

Hérite de la version de `staticfiles` pour conserver le service des fichiers statiques (admin, Swagger).
`apps.core` doit rester AVANT `django.contrib.staticfiles` dans INSTALLED_APPS pour que cette commande l'emporte.
"""
from django.contrib.staticfiles.management.commands.runserver import Command as StaticfilesRunserverCommand


class Command(StaticfilesRunserverCommand):
    default_port = "8080"
