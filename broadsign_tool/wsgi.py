import os
from django.core.wsgi import get_wsgi_application
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'broadsign_tool.settings')
application = get_wsgi_application()
