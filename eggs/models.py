from django.contrib.auth import get_user_model
from django.db import models

from .constants import EGG_SIZE_CHOICES


User = get_user_model()


class ChickenCoop(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name="ชื่อเล้าไก่")
    description = models.TextField(blank=True, verbose_name="รายละเอียดเพิ่มเติม")
    max_capacity = models.IntegerField(default=100000, verbose_name="ความจุสูงสุด (ฟอง)")

    def current_egg_count(self):
        return self.eggs.count()

    def __str__(self):
        return self.name


class Egg(models.Model):
    coop = models.ForeignKey(
        ChickenCoop,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eggs",
        verbose_name="มาจากเล้า",
    )
    code = models.CharField(max_length=20, unique=True, verbose_name="รหัสไข่ไก่")
    size = models.IntegerField(choices=EGG_SIZE_CHOICES, default=3, verbose_name="ขนาด/เบอร์ไข่")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"], name="egg_created_at_idx"),
            models.Index(fields=["size", "-created_at"], name="egg_size_created_idx"),
            models.Index(fields=["coop", "-created_at"], name="egg_coop_created_idx"),
        ]

    def __str__(self):
        return f"{self.code} - {self.get_size_display()}"


class ImportBatch(models.Model):
    STATUS_CHOICES = [
        ("success", "สำเร็จ"),
        ("partial", "สำเร็จบางส่วน"),
        ("failed", "ล้มเหลว"),
    ]

    source_name = models.CharField(max_length=255, verbose_name="แหล่งข้อมูล")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="success", verbose_name="สถานะ")
    total_rows = models.PositiveIntegerField(default=0, verbose_name="จำนวนแถวทั้งหมด")
    created_count = models.PositiveIntegerField(default=0, verbose_name="นำเข้าสำเร็จ")
    skipped_count = models.PositiveIntegerField(default=0, verbose_name="ข้าม")
    error_count = models.PositiveIntegerField(default=0, verbose_name="ผิดพลาด")
    notes = models.TextField(blank=True, verbose_name="รายละเอียด")
    imported_at = models.DateTimeField(auto_now_add=True, verbose_name="เวลานำเข้า")

    class Meta:
        ordering = ["-imported_at"]
        indexes = [
            models.Index(fields=["-imported_at"], name="imported_at_idx"),
            models.Index(fields=["source_name", "-imported_at"], name="import_source_time_idx"),
        ]
        verbose_name = "ประวัติการนำเข้า"
        verbose_name_plural = "ประวัติการนำเข้า"

    def __str__(self):
        return f"{self.source_name} - {self.created_count}/{self.total_rows} ฟอง"


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    fullname = models.CharField(max_length=100, null=True, blank=True, verbose_name="ชื่อ")
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True, verbose_name="รูปโปรไฟล์")
    bio = models.TextField(null=True, blank=True, verbose_name="ข้อมูลส่วนตัว")
    website = models.URLField(null=True, blank=True, verbose_name="เว็บไซต์")

    COOP_CHOICES = [
        (1, "เล้าที่ 1"),
        (2, "เล้าที่ 2"),
        (3, "เล้าที่ 3"),
        (4, "เล้าที่ 4"),
        (5, "เล้าที่ 5"),
        (6, "เล้าที่ 6"),
        (7, "เล้าที่ 7"),
        (8, "เล้าที่ 8"),
        (9, "เล้าที่ 9"),
        (10, "เล้าที่ 10"),
        (11, "เล้าที่ 11"),
        (12, "เล้าที่ 12"),
        (13, "เล้าที่ 13"),
        (14, "เล้าที่ 14"),
        (15, "เล้าที่ 15"),
    ]
    coop_number = models.IntegerField(choices=COOP_CHOICES, default=1, verbose_name="เล้าไก่ที่ดูแล")

    def __str__(self):
        return self.user.username
