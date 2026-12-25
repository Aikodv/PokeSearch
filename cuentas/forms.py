from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm


class RegistroForm(UserCreationForm):
    username = forms.CharField(
        label="Nombre de entrenador",
        max_length=20,
        help_text="Hasta 20 caracteres. Es el que aparece en el ranking.",
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}),
    )

    class Meta(UserCreationForm.Meta):
        fields = ("username",)


class EntrarForm(AuthenticationForm):
    username = forms.CharField(
        label="Nombre de entrenador", widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True})
    )
