from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from leaflet.admin import LeafletGeoAdmin
from simple_history.admin import SimpleHistoryAdmin

from xplanung_light.models import (AdministrativeOrganization, BPlan, BPlanBeteiligung, ConsentOption,
                                   ContactOrganization, License, LoginSperre, UserProfile, Uvp)

# from formset.admin import ModelAdmin - erst in späteren Versionen verfügbar
# https://django-organizations.readthedocs.io/en/latest/cookbook.html#extending-the-base-admin-classes
"""
from organizations.base_admin import (
    BaseOwnerInline,
    BaseOrganizationAdmin,
    BaseOrganizationUserAdmin,
    BaseOrganizationOwnerAdmin,
)
"""
from xplanung_light.models import AdminOrgaUser


class UserAdmin(BaseUserAdmin):
    list_filter = BaseUserAdmin.list_filter + ("last_login",)  # pyright: ignore[reportOperatorIssue]
    list_display = BaseUserAdmin.list_display + ("last_login",)  # pyright: ignore[reportOperatorIssue]

    @admin.display(description="Anmeldesperre")
    def anmeldesperre_anzeige(self, obj):
        """Zeigt die Sperre auf der Nutzerseite — gesehen wird sie sonst
        nur, wenn man die eigene Anmeldesperren-Liste kennt."""
        sperre = getattr(obj, "login_sperre", None)
        if sperre is None or (sperre.fehlversuche == 0
                              and sperre.gesperrt_seit is None):
            return "—"
        if sperre.ist_gesperrt:
            return "Gesperrt seit %s (%d Fehlversuche)" % (
                sperre.gesperrt_seit, sperre.fehlversuche)
        return "%d Fehlversuch(e), zuletzt %s" % (
            sperre.fehlversuche, sperre.letzte_fehlung)

    readonly_fields = BaseUserAdmin.readonly_fields + ("anmeldesperre_anzeige",)
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Anmeldesperre", {"fields": ("anmeldesperre_anzeige",)}),
    )


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


class LoginSperreAdmin(admin.ModelAdmin):
    """Anmeldesperren einsehen und zuruecksetzen.

    Alle Zaehlerfelder sind schreibgeschuetzt: der Weg zurueck ist die
    Aktion, nicht das von Hand gesetzte `gesperrt_seit = null` — so
    bleiben Zaehler und Sperrzeit die Wahrheit ueber das, was passiert
    ist. Ausnahmefaelle (auch Administratoren werden gesperrt) fangen
    ausserdem die zeitliche Grenze und das Kommando
    `login_sperre_zuruecksetzen` ab."""
    list_display = ("user", "email", "fehlversuche", "letzte_fehlung",
                    "gesperrt_seit", "ist_gesperrt")
    list_filter = ("gesperrt_seit",)
    search_fields = ("user__username", "user__email")
    ordering = ("-letzte_fehlung",)
    readonly_fields = ("user", "fehlversuche", "letzte_fehlung",
                       "gesperrt_seit")
    actions = ["aufheben"]
    # Leere Liste blendet bei Django den Aktions-Auswahlkasten aus — ohne
    # Hinweis hielte man das Fehlen der Ruecksetzung fuer einen Fehler
    # (im Testsystem so aufgetreten).
    change_list_template = "admin/xplanung_light/loginsperre/change_list.html"

    @admin.display(description="E-Mail", ordering="user__email")
    def email(self, obj):
        """Die E-Mail fuehrt der Nutzer, nicht die Sperre — bestellbar und
        durchsuchbar ueber den Nutzer."""
        return obj.user.email

    @admin.display(boolean=True, description="gesperrt")
    def ist_gesperrt(self, obj):
        return obj.ist_gesperrt

    @admin.action(description="Anmeldesperre(n) aufheben und Zähler zurücksetzen")
    def aufheben(self, request, queryset):
        aktualisiert = queryset.update(fehlversuche=0, gesperrt_seit=None)
        self.message_user(request,
                          "%d Anmeldesperre(n) aufgehoben." % aktualisiert)


admin.site.register(LoginSperre, LoginSperreAdmin)


class RichtextAdmin(SimpleHistoryAdmin):
    # Herausnehmen der Richtext Felder - hierfür benötigen wir spezielle django-formset forms
    exclude = ["beschreibung"]


admin.site.register(BPlanBeteiligung, RichtextAdmin)


class HistoryGeoAdmin(SimpleHistoryAdmin, LeafletGeoAdmin):
    pass


admin.site.register(BPlan, HistoryGeoAdmin)
admin.site.register(License, HistoryGeoAdmin)
admin.site.register(Uvp, HistoryGeoAdmin)
admin.site.register(ContactOrganization, HistoryGeoAdmin)
admin.site.register(AdministrativeOrganization, HistoryGeoAdmin)
admin.site.register(AdminOrgaUser)

# https://docs.djangoproject.com/en/4.2/topics/auth/customizing/
# Define an inline admin descriptor for Employee model
# which acts a bit like a singleton


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = "UserProfiles"


# admin.site.register(BPlanBeteiligung, SimpleHistoryAdmin)
# admin.site.register(ConsentOption)
