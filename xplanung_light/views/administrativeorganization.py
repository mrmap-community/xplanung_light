from django.views.generic import (UpdateView)
from xplanung_light.models import AdministrativeOrganization, BPlan
from django.urls import reverse_lazy
from django_tables2 import SingleTableView

from xplanung_light.tables import AdministrativeOrganizationTable, AdministrativeOrganizationPublishingTable, AdministrativeOrganizationPublishingPublicTable
from django.urls import reverse_lazy
from django.contrib.messages.views import SuccessMessageMixin
from xplanung_light.forms import AdministrativeOrganizationUpdateForm
from django.db.models import Subquery, OuterRef
from django.db.models import Q, Count
from dal import autocomplete
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.contrib.auth.mixins import LoginRequiredMixin
from xplanung_light.views.user import ExtentUserOrgaInfo

class AdministrativeOrganizationAutocomplete(autocomplete.Select2QuerySetView):
    def get_queryset(self):
        # Don't forget to filter out results depending on the visitor !
        if not self.request.user.is_authenticated:
            return AdministrativeOrganization.objects.none()
        qs = AdministrativeOrganization.objects.all()
        if self.q:
            qs = qs.filter(name__istartswith=self.q)
        return qs


class AdministrativeOrganizationPublishingListView(LoginRequiredMixin, ExtentUserOrgaInfo, SingleTableView):
    """
    Tabellen View zur Auflistung der Pläne der einzelnen Gebietskörperschaften (AdministrativeOrganization) mit den 
    Zugriffspunkten der jeweiligen die OGC-Dienste 
    """
    model = AdministrativeOrganization
    table_class = AdministrativeOrganizationPublishingTable
    template_name = 'xplanung_light/orga_publishing_list.html'
    success_url = reverse_lazy("orga-publishing-list") 

    def get_queryset(self):
        qs = super().get_queryset().only('id', 'name', 'ls', 'ks', 'gs')
        if self.request.user.is_superuser:
            qs = qs.filter(Q(bplan__isnull=False) | Q(fplan__isnull=False)).distinct()
        else:
            qs = qs.filter(Q(bplan__isnull=False) | Q(fplan__isnull=False), users=self.request.user).distinct()
        qs = qs.annotate(
                num_bplan=Count('bplan', distinct=True),
                num_bplan_public=Count('bplan', distinct=True, filter=Q(bplan__public=True)),
                num_fplan=Count('fplan', distinct=True),
                num_fplan_public=Count('fplan', distinct=True, filter=Q(fplan__public=True)),
                # Datumsvergleich, kein Zeitstempelvergleich — dieselben Felder wie in
                # den Beteiligungslisten und in der Karte (views.ows_beteiligungen)
                num_fplan_beteiligung=Count('fplan', distinct=True, filter=Q(fplan__public=True) & Q(fplan__beteiligungen__end_datum__gte=timezone.localdate()) & Q(fplan__beteiligungen__bekanntmachung_datum__lte=timezone.localdate())),
                num_bplan_beteiligung=Count('bplan', distinct=True, filter=Q(bplan__public=True) & Q(bplan__beteiligungen__end_datum__gte=timezone.localdate()) & Q(bplan__beteiligungen__bekanntmachung_datum__lte=timezone.localdate())),
        )
        return qs
    

class AdministrativeOrganizationPublishingListPublicView(ExtentUserOrgaInfo, SingleTableView):
    """
    Tabellen View zur Auflistung der Pläne der einzelnen Gebietskörperschaften (AdministrativeOrganization) mit den 
    Zugriffspunkten der jeweiligen die OGC-Dienste 
    """
    model = AdministrativeOrganization
    table_class = AdministrativeOrganizationPublishingPublicTable
    template_name = 'xplanung_light/orga_publishing_list.html'
    success_url = reverse_lazy("orga-publishing-list-public") 

    def get_queryset(self):
        qs = super().get_queryset().only('id', 'name', 'ls', 'ks', 'gs')
        qs = qs.filter(Q(bplan__isnull=False, bplan__public=True) | Q(fplan__isnull=False, fplan__public=True)).distinct()
        qs = qs.annotate(
                #num_bplan=Count('bplan', distinct=True),
                num_bplan_public=Count('bplan', distinct=True, filter=Q(bplan__public=True)),
                #num_fplan=Count('fplan', distinct=True),
                num_fplan_public=Count('fplan', distinct=True, filter=Q(fplan__public=True)),
                # Datumsvergleich, kein Zeitstempelvergleich — dieselben Felder wie in
                # den Beteiligungslisten und in der Karte (views.ows_beteiligungen)
                num_fplan_beteiligung=Count('fplan', distinct=True, filter=Q(fplan__public=True) & Q(fplan__beteiligungen__end_datum__gte=timezone.localdate()) & Q(fplan__beteiligungen__bekanntmachung_datum__lte=timezone.localdate())),
                num_bplan_beteiligung=Count('bplan', distinct=True, filter=Q(bplan__public=True) & Q(bplan__beteiligungen__end_datum__gte=timezone.localdate()) & Q(bplan__beteiligungen__bekanntmachung_datum__lte=timezone.localdate())),
        )
        return qs
    

class AdministrativeOrganizationListView(ExtentUserOrgaInfo, LoginRequiredMixin, SingleTableView):
    """
    Liste der Organisations-Datensätze.

    Klasse für die Anzeige aller Organisationen, für die ein Nutzer Administrationsberechtigungen hat. 
    """
    model = AdministrativeOrganization
    table_class = AdministrativeOrganizationTable
    template_name = 'xplanung_light/organization_list.html'
    success_url = reverse_lazy("organization-list") 

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return context

    def get_queryset(self):
        if self.request.user.is_superuser:
        #if True:
            qs = AdministrativeOrganization.objects.annotate(last_changed=Subquery(
                AdministrativeOrganization.history.filter(id=OuterRef("pk")).order_by('-history_date').values('history_date')[:1]
            )).order_by('-last_changed').only('id', 'name', 'name_part', 'ls', 'ks', 'gs', 'ts')
        else:
            qs = AdministrativeOrganization.objects.filter(admin_orga_users__user=self.request.user, admin_orga_users__is_admin=True).annotate(last_changed=Subquery(
                AdministrativeOrganization.history.filter(id=OuterRef("pk")).order_by('-history_date').values('history_date')[:1]
            )).order_by('-last_changed').only('id', 'name', 'name_part', 'ls', 'ks', 'gs', 'ts')
        return qs


class AdministrativeOrganizationUpdateView(ExtentUserOrgaInfo, LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    """
    Editieren eines Organisations-Datensatzes.

    """
    form_class = AdministrativeOrganizationUpdateForm
    model = AdministrativeOrganization
    success_url = reverse_lazy("organization-list") 
    success_message = "Organisation wurde aktualisiert!"

    def get_form(self, form_class=None):
        success_url = self.get_success_url()
        form = super().get_form(form_class)
        return form
    
    def form_valid(self, form):
        object=self.get_object()
        self.success_message = "Organisation *" + object.name + "* aktualisiert!" 
        return super().form_valid(form)
    
    def get_object(self):
        object = super().get_object()
        if self.request.user.is_superuser == False:
            for user in object.admin_orga_users.all():
                if user.user == self.request.user and user.is_admin:                    
                    return object
            raise PermissionDenied("Nutzer hat keine Berechtigungen das Objekt zu bearbeiten oder zu löschen!")
        return object  