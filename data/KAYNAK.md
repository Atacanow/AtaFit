# Veri seti

**Gym Members Exercise Dataset**: Vala Khorasani, Kaggle, 2024
<https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset>

- Dosya: `gym_members_exercise_tracking.csv` (Kaggle'daki dosyanın değiştirilmemiş kopyası, 65.136 bayt)
- 973 satır, 15 sütun; eksik değer ve tekrar eden satır yok
- Hedef: `Experience_Level` (1 Başlangıç: 376, 2 Orta: 406, 3 İleri: 191)
- Lisans: [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0); veri sahibinin lisansıyla yeniden dağıtılıyor

| Sütun | Açıklama | Modelde |
|---|---|:-:|
| Age | Yaş | ✓ |
| Gender | Cinsiyet (Male / Female) | ✓ |
| Weight (kg) | Kilo | ✓ |
| Height (m) | Boy | ✓ |
| Max_BPM | Antrenmanda en yüksek nabız | |
| Avg_BPM | Antrenmanda ortalama nabız | |
| Resting_BPM | Dinlenik nabız | ✓ |
| Session_Duration (hours) | Seans süresi | (sızıntı, çıkarıldı) |
| Calories_Burned | Seansta yakılan kalori | |
| Workout_Type | Antrenman türü | |
| Fat_Percentage | Yağ oranı | ✓ |
| Water_Intake (liters) | Günlük su | ✓ |
| Workout_Frequency (days/week) | Haftalık antrenman günü | ✓ |
| Experience_Level | Hedef: deneyim seviyesi | hedef |
| BMI | Beden kitle indeksi | ✓ |

Modelde yalnızca kullanıcının cihazsız bilebileceği 9 bilgi var; antrenman sırasında ölçülen nabız ve kalori sitede sorulmuyor. Seans süresi seviyeyi neredeyse tek başına belirlediği için (hedef sızıntısı) çıkarıldı.
