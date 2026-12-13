from django.contrib.auth.views import PasswordResetView
from django.urls import reverse_lazy
from xplanung_light.forms import UsernamePasswordResetForm
from django.conf import settings
from django.urls import reverse_lazy, reverse
from django.http import HttpResponseRedirect
from django.views.generic import UpdateView
from django.contrib.messages.views import SuccessMessageMixin
from django.contrib.auth.mixins import LoginRequiredMixin
from xplanung_light.views.user import ExtentUserOrgaInfo
from xplanung_light.models import UserProfile
from xplanung_light.forms import UserProfileUpdateForm
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.views import LoginView
from django.shortcuts import render
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from xplanung_light.forms import AktivierungsAuthenticationForm
from xplanung_light.helper.aktivierung import aktivierungs_token_generator

class CustomPasswordResetView(PasswordResetView):

    form_class = UsernamePasswordResetForm
    template_name = "registration/password_reset_form.html"
    success_url = reverse_lazy("password_reset_done")
    from_email = settings.XPLANUNG_LIGHT_CONFIG['metadata_contact']['email']

    @property
    def extra_email_context(self):
        # Das Protokoll der Links in der Reset-Mail wurde früher schon im
        # Klassenrumpf beim Import festgelegt; so wird die Einstellung pro
        # Anfrage gelesen und eine Umstellung wirkt ohne Neustart.
        if settings.XPLANUNG_LIGHT_CONFIG['mapfile_force_online_resource_https'] == True:
            return {'protocol': 'https'}
        return None


class CustomProfileUpdateView(ExtentUserOrgaInfo, LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    """
    Editieren von Attributen des Nutzerprofils (user.email, user__userprofile.phone)
    """
    form_class = UserProfileUpdateForm
    template_name = "registration/user_profile_form.html"
    queryset = UserProfile.objects.all()
    success_message = "Profil wurde aktualisiert!"
    success_url = reverse_lazy('home')
    def get_initial(self):
        """Hier wird das Formular mit Daten gefüllt, die nicht im Modell stecken"""
        initial = super().get_initial()
        if self.request.user.is_authenticated:
            initial['email'] = self.request.user.email
        return initial
    def form_valid(self, form):
        # Check ob user auch self.request.user ist
        if not self.kwargs['pk'] == self.request.user.userprofile.pk:
            form.add_error(None, "Profil gehört nicht dem angemeldeten Nutzer!")
            return super().form_invalid(form)
        profile = form.save()
        user = profile.user
        user.email = form.cleaned_data['email']
        user.save()
        messages.add_message(self.request, messages.SUCCESS, "Profil aktualisiert!")
        return HttpResponseRedirect(reverse('user_profile_update', kwargs={'pk': self.get_object().id}))
    



class CustomLoginView(LoginView):
    """Login mit verständlicher Meldung für Konten, deren E-Mail-Adresse noch nicht bestätigt wurde."""
    form_class = AktivierungsAuthenticationForm
    next_page = "home"


def register_activate(request, uidb64, token):
    """
    Aktiviert ein Konto über den Link aus der Aktivierungsmail. Ungültige, abgelaufene oder bereits
    verwendete Links liefern eine Hinweisseite (Status 200), keinen Fehler.
    """
    User = get_user_model()
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    validlink = user is not None and aktivierungs_token_generator.check_token(user, token)
    if validlink:
        user.is_active = True
        user.save(update_fields=["is_active"])
    return render(request, "registration/register_activate.html", {
        "validlink": validlink,
        "metadata_contact": settings.XPLANUNG_LIGHT_CONFIG['metadata_contact'],
    })
