from django import forms
from django.utils import timezone
from secrets import token_hex

from .constants import EGG_SIZE_CHOICES
from .models import ChickenCoop, Egg, Profile


FIELD_CLASS = (
    "w-full border border-slate-300 rounded-lg p-2.5 text-sm "
    "focus:outline-none focus:ring-2 focus:ring-amber-500"
)


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["fullname", "avatar", "bio", "website"]


class EggForm(forms.ModelForm):
    class Meta:
        model = Egg
        fields = ["coop", "size"]
        widgets = {
            "coop": forms.Select(attrs={"class": FIELD_CLASS}),
            "size": forms.Select(attrs={"class": FIELD_CLASS}),
        }

    def save(self, commit=True):
        egg = super().save(commit=False)
        if not egg.code:
            egg.code = self._generate_code()
        if commit:
            egg.save()
            self.save_m2m()
        return egg

    def _generate_code(self):
        timestamp = timezone.localtime().strftime("%y%m%d%H%M%S")
        for _ in range(10):
            code = f"EG{timestamp}{token_hex(2).upper()}"
            if not Egg.objects.filter(code=code).exists():
                return code
        return f"EG{timestamp}{token_hex(3).upper()}"[:20]


class EggFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="ค้นหา",
        widget=forms.TextInput(attrs={
            "class": FIELD_CLASS,
            "placeholder": "ค้นหาเล้าหรือรหัสอัตโนมัติ",
        }),
    )
    size = forms.ChoiceField(
        required=False,
        label="เบอร์ไข่",
        choices=[("", "ทุกเบอร์")] + EGG_SIZE_CHOICES,
        widget=forms.Select(attrs={"class": FIELD_CLASS}),
    )
    coop = forms.ModelChoiceField(
        queryset=ChickenCoop.objects.none(),
        required=False,
        label="เล้าไก่",
        empty_label="ทุกเล้า",
        widget=forms.Select(attrs={"class": FIELD_CLASS}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["coop"].queryset = ChickenCoop.objects.order_by("name")


class ModbusSettingsForm(forms.Form):
    port = forms.CharField(
        initial="/dev/tty.usbserial-XXXX",
        label="Serial port",
        widget=forms.TextInput(attrs={"class": FIELD_CLASS}),
    )
    slave_id = forms.IntegerField(
        initial=1,
        min_value=1,
        max_value=247,
        label="Slave ID",
        widget=forms.NumberInput(attrs={"class": FIELD_CLASS}),
    )
    start_register = forms.IntegerField(
        initial=0,
        min_value=0,
        label="Start register",
        widget=forms.NumberInput(attrs={"class": FIELD_CLASS}),
    )
    count = forms.IntegerField(
        initial=7,
        min_value=1,
        max_value=7,
        label="จำนวน register",
        widget=forms.NumberInput(attrs={"class": FIELD_CLASS}),
    )
    baudrate = forms.IntegerField(
        initial=9600,
        min_value=1200,
        label="Baudrate",
        widget=forms.NumberInput(attrs={"class": FIELD_CLASS}),
    )
    parity = forms.ChoiceField(
        initial="N",
        choices=[("N", "None"), ("E", "Even"), ("O", "Odd")],
        label="Parity",
        widget=forms.Select(attrs={"class": FIELD_CLASS}),
    )
    stopbits = forms.ChoiceField(
        initial="1",
        choices=[("1", "1"), ("2", "2")],
        label="Stop bits",
        widget=forms.Select(attrs={"class": FIELD_CLASS}),
    )
    interval = forms.FloatField(
        initial=2.0,
        min_value=0.2,
        label="Interval",
        widget=forms.NumberInput(attrs={
            "class": FIELD_CLASS,
            "step": "0.1",
        }),
    )
    coop = forms.ModelChoiceField(
        queryset=ChickenCoop.objects.none(),
        required=False,
        label="เล้าไก่",
        widget=forms.Select(attrs={"class": FIELD_CLASS}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["coop"].queryset = ChickenCoop.objects.order_by("name")
