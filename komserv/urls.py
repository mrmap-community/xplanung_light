"""
URL configuration for komserv project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.conf import settings
from django.urls import include, path
from django.contrib.staticfiles.urls import staticfiles_urlpatterns

from xplanung_light.views.ows_zwischenablagen import ows_zwischenablagen

# Die Debug-Toolbar wird nur in der Entwicklungsumgebung installiert (dev.py). Sie hier
# unbedingt zu importieren wuerde bedeuten: jede Produktion haette die Toolbar-App und
# ihre Routen, auch wenn sie nie eingeschaltet ist.
if 'debug_toolbar' in settings.INSTALLED_APPS:
    from debug_toolbar.toolbar import debug_toolbar_urls
else:
    def debug_toolbar_urls():
        return []

urlpatterns = [
    # Die Routen von django-organizations waren hier eingebunden: organizations.urls
    # unter /accounts/ (elf Routen: organization_list, _add, _detail, _edit, _delete,
    # organization_user_list, _add, _remind, _detail, _edit, _delete) und das
    # Einladungsbackend unter /invitations/ (invitations_register). Beide sind seit dem
    # externen Audit 9.12.2026, Befund 2, wieder entfernt. Messung vorher, an diesem
    # Stand:
    #
    #   * Angemeldete Person ohne jede Rolle legte mit POST /accounts/add/ eine
    #     Organisation an und war im selben Moment deren Eigner (OrganizationAddForm
    #     legt OrganizationUser und OrganizationOwner fuer die anlegende Person an):
    #     /accounts/add/ lieferte 200, das POST leitete mit 302 weiter, die Organisation
    #     stand in der Bank.
    #   * In dieser eigenen Organisation ist man damit Admin, also war auch POST
    #     /accounts/<pk>/people/add/ mit einer fremden Adresse durchgaengig: eine Mail
    #     "You've been invited!" an victim@example.net, versandt vom Absender der
    #     Installation. Fuer die unbekannte Adresse wurden ausserdem ein inaktives
    #     Nutzerkonto samt Invitation angelegt. Fremde Organisationen wehren sich mit
    #     403 - der Weg fuehrt immer ueber die selbst angelegte.
    #   * Anonym waren die Routen nicht zu erreichen (302 auf /accounts/login/), aber
    #     /register/ loggt sofort ein: die Huerde ist eine Minute Arbeit.
    #
    # Entfernt ist beides ersatzlos, gemessen an den zwoelf Namen der beiden Includes:
    #
    #   * Keine Projektseite und keine Projekt-View benutzt einen davon. Nachgesehen mit
    #     grep ueber *.py, *.html, *.rst und *.txt in xplanung_light/, komserv/ und
    #     docs/: ein einziger Treffer, und das ist ein Template-Dateiname
    #     (views/administrativeorganization.py: 'xplanung_light/organization_list.html').
    #   * Keine Kollision: die zwoelf Namen kommen im Resolver sonst nirgends vor. Die
    #     eigenen Organisationsrouten der App heissen anders (organization-list,
    #     organization-update, manage-organization-users-*) und laufen weiter.
    #   * Login, Logout und Passwort-Reset kommen aus xplanung_light.urls und liegen nur
    #     zufaellig auch unter /accounts/ (Zeilen 35 bis 50 dort). Vorgemessen mit
    #     resolve(): /accounts/login/, /accounts/logout/ und
    #     /accounts/password_reset/ zeigen auf die Views des Projekts - das Include von
    #     organizations.urls mustert diese Pfade gar nicht (nur '', 'add/' und
    #     '<int:organization_pk>/').
    #
    # An der App selbst aendert sich nichts: die Modelle von django-organizations
    # bleiben in INSTALLED_APPS (AdministrativeOrganization erbt daraus), das
    # Admin-Interface der App und die eigenen Rollen-Views arbeiten unveraendert. Was
    # fehlt, sind nur die beiden selbst eingebundenen Routensaetze des Pakets.
    path("pdf/", include("pdfcompress.urls")),
    path("", include("xplanung_light.urls")),
    # Die Verwaltungsoberflaeche fuer die OWS-Zwischenablagen. Sie MUSS vor
    # path('admin/', ...) stehen: das admin-Routenmuster mustert alles unter
    # /admin/ und wuerde den Pfad sonst als Modell-Pk von xplanung_light
    # lesen (und mit 404 ablehnen). admin.site.admin_view uebernimmt die
    # Personal-Pruefung (has_permission) und haengt csrf_protect sowie
    # never_cache selbst an — im Django-Quelltext nachgelesen, nicht
    # vorausgesetzt. Angemeldete ohne is_staff antworten deshalb mit 302 auf
    # die Admin-Login-Seite, nicht mit 403; getestet wird der POST, weil er
    # loescht (tests/test_admin_ows_zwischenablagen.py).
    path('admin/xplanung_light/ows-zwischenablagen/',
         admin.site.admin_view(ows_zwischenablagen),
         name='xplanung-ows-zwischenablagen'),
    path('admin/', admin.site.urls)
]
urlpatterns += staticfiles_urlpatterns() + debug_toolbar_urls()