"""
Obergrenzen und Cross-Origin-Werte für die OGC-Endpunkte.

Zwei Dinge, die beide an einer Stelle sitzen müssen, weil sie mehrere Views
gleichermaßen angehen: die Obergrenze der Pläne pro Antwort und der Wert des
Cross-Origin-Headers.

Ohne Begrenzung kann ein einzelner GetFeatureInfo-Klick in eine übersichtsseite
(oder ein direkter Aufruf der html-Listen) bei großen Planbeständen beliebig
viele Pläne liefern: die Antwortseiten werden unbenutzbar langsam und eignen
sich als Denial-of-Service-Vektor gegen einen anonym erreichbaren Endpunkt.

Die Obergrenze wird zentral in den Settings definiert
(XPLANUNG_LIGHT_CONFIG['getfeatureinfo_max_plaene']). Klassische
MapServer-FeatureInfo-Templates unter
xplanung_light/mapserver/templates/ können die Zahl der Features nicht selbst
begrenzen und enthalten nur einen Hinweis auf diese Einstellung; die
Python-Kürzung ist deshalb die Durchsetzung, zumal der OWS-Proxy
INFO_FORMAT=text/html auf GML umbiegt und das MapServer-Template dort gar nicht
ausgewertet wird.
"""

from django.conf import settings

# Fallback, falls der Settings-Schlüssel in einer Installation fehlt
STANDARD_OBERGRENZE = 50

# Parameter, die kein Aufrufer an MapServer durchgereicht bekommen soll
# (siehe verwerfe_ows_schreibparameter). Klein geschrieben: der Vergleich in der
# Funktion nimmt name.lower() ab, so wie die Views es bei info_format halten.
OWS_VERBOTENE_PARAMETER = ("sld", "sld_body")


def max_plaene_getfeatureinfo():
    """
    Holt die Obergrenze der Pläne pro GetFeatureInfo-Antwort aus den Settings.

    Rückgabe:
        Ganzzahl, Standard 50.
    """
    return settings.XPLANUNG_LIGHT_CONFIG.get(
        'getfeatureinfo_max_plaene', STANDARD_OBERGRENZE)


def verwerfe_ows_schreibparameter(qs):
    """
    Entfernt Parameter, die MapServer von einem Aufrufer keine Anweisung geben sollen.

    PARAMETER:
        qs: Dict aus parse_qs(request.META['QUERY_STRING'])

    RÜCKGABE:
        Liste der entfernten Parameternamen (leer, wenn nichts zu entfernen war).

    SLD und SLD_BODY weisen MapServer eine SLD-Datei zu. Bei einer URL holt MapServer
    sie selbst — gemessen an MapServer 8.4/libmapserver.so.2 mit einem Lauscher auf
    127.0.0.1: die Anwendung hat die Anfrage gestellt und danach 30 s in
    ``msHTTPExecuteRequests(): HTTP request error. HTTP: TIMEOUT of 30 seconds
    exceeded`` gehangen. Ein anonymer Aufruf kann damit beliebige Ziele im internen
    Netz anfragen (blind, die Antwort bleibt in MapServer) und die Arbeiterprozesse
    blockieren, die hinter Gunicorn mit sync-Workern sitzen. MapServer bietet für
    dieses Nachladen keinen Schalter: die in libmapserver.so.2 enthaltenen
    Konfigurationsoptionen (MS_MAP_NO_PATH, MS_TEMPPATH und Verwandte) kennen kein
    Gegenstück, und der im Audit vorgeschlagene Metadatenschlüssel
    ``ows_sld_enabled`` kommt in dieser Fassung gar nicht vor (nachgesehen mit
    ``strings``). Die Sperre muss also hier sitzen.

    WFS-FILTER bleibt durchgereicht: es ist Kern von GetFeature und holt keine
    fremde URL. MAP und TEMPLATE sind wirkungslos, weil der Mapfile-String aus den
    eigenen Vorlagen kommt und nicht aus der Anfrage.
    """
    entfernt = []
    for name in list(qs):
        if name.lower() in OWS_VERBOTENE_PARAMETER:
            entfernt.append(name)
            del qs[name]
    return entfernt


def kuerze_feature_count(qs, max_anzahl):
    """
    Begrenzt FEATURE_COUNT in einer mit parse_qs gelesenen Parameterliste.

    Die Werte werden in der übergebenen Liste ersetzt, damit der Aufrufer sie wie
    bisher an mapscript.OWSRequest.setParameter übergeben kann. Der
    Parametername wird unabhängig von der Groß-/Kleinschreibung gefunden, so wie
    es die Views auch bei info_format halten. Werte unter der Obergrenze und
    nicht parsebare Werte bleiben unverändert; Letztere meldet der MapServer
    selbst als Fehler.

    PARAMETER:
        qs: Dict aus parse_qs(request.META['QUERY_STRING'])
        max_anzahl: Obergrenze aus max_plaene_getfeatureinfo()

    FEATURE_COUNT ist ein Parameter von GetFeatureInfo. Bei anderen Anfragen
    (etwa WFS GetFeature, das dieselbe View bedient) bleibt qs unverändert.
    """
    anfrage = next((werte[0] for name, werte in qs.items()
                    if name.lower() == 'request' and werte), '')
    if anfrage.lower() != 'getfeatureinfo':
        return qs
    for name, werte in list(qs.items()):
        if name.lower() != 'feature_count':
            continue
        gekuerzt = []
        for wert in werte:
            try:
                gekuerzt.append(str(min(int(wert), max_anzahl)))
            except ValueError:
                gekuerzt.append(wert)
        qs[name] = gekuerzt
    return qs


def kuerze_id_parameter(request, parameter, max_anzahl):
    """
    Kürzt eine Komma-separierte ID-Liste im GET-Parameter auf max_anzahl Einträge.

    Gekürzt wird direkt im Request, damit nachgelagerte Filter (django-filter)
    gar nicht erst die komplette Liste zu Gesicht bekommen. Leere oder kurze
    Listen bleiben unangetastet.
    """
    wert = request.GET.get(parameter)
    if not wert:
        return
    ids = [eintrag for eintrag in wert.split(',') if eintrag.strip()]
    if len(ids) <= max_anzahl:
        return
    war_mutable = request.GET._mutable
    request.GET._mutable = True
    request.GET[parameter] = ','.join(ids[:max_anzahl])
    request.GET._mutable = war_mutable


def cors_erlaubnis(request=None):
    """
    Wert für den Header 'Access-Control-Allow-Origin' einer OGC-Antwort.

    Ohne Konfiguration (Standard) ist der Wert '*' — die Karten- und Objektdienste waren
    immer für jede Einbettung offen, und eine stillschweigende Einengung reißt
    bestehende Einbettungen in Portalen ab. Wer es eng haben will, trägt die erlaubten
    Origin-Adressen in XPLANUNG_LIGHT_CORS_ERLAUBTE_HOSTS ein (Vorlage:
    komserv/settings/prod.example.py). Dann gilt:

      * Anfrage ohne Origin-Kopf (kein Browser-Cross-Origin-Fall, z. B. ein direkter
        Aufruf oder ein Kartenclient) -> '*', damit solche Clients nicht scheitern
      * Anfrage mit Origin aus der Liste -> genau dieser Origin
      * Anfrage mit einem anderen Origin -> '*' nicht mehr; die Antwort bekommt keine
        Cross-Origin-Erlaubnis und der Browser verwirft sie

    Rückgabe:
        Header-Wert als Zeichenkette.
    """
    erlaubt = getattr(settings, 'XPLANUNG_LIGHT_CORS_ERLAUBTE_HOSTS', None) or []
    if erlaubt == '*':
        return '*'
    if not erlaubt:
        return '*'
    if request is None:
        # Kein Request bekannt (außerhalb eines Request-Kontexts aufgerufen): die
        # engste mögliche Antwort ist der erste erlaubte Origin.
        return erlaubt[0]
    origin = request.META.get('HTTP_ORIGIN', '')
    if not origin:
        return '*'
    return origin if origin in erlaubt else ''
