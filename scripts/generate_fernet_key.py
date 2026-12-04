#Génère une clé Fernet à coller dans .env (AIRFLOW__CORE__FERNET_KEY=...).

import base64
import os

if __name__ == "__main__":
    # Une clé Fernet est simplement 32 octets aléatoires encodés en base64 urlsafe.
    # Génération sans dépendance externe (pas besoin d'installer 'cryptography').
    key = base64.urlsafe_b64encode(os.urandom(32))
    print(key.decode())
