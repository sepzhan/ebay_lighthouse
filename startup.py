import os

# os.system('python create_ini_file.py')
# os.system('uwsgi --ini uwsgi.ini')

os.system("python create_gunicorn_conf.py")
os.system("gunicorn -c gunicorn.conf.py lighthouse.wsgi:application")
