-- Permite que "python manage.py test" cree la base temporal test_campusgo en Codespaces
GRANT ALL PRIVILEGES ON `test_campusgo`.* TO 'campusgo_user'@'%';
