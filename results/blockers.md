# Blokaj Denetimi — Değerlendirme Bütünlüğü (SağlıkCebim / Diagnostics makalesi)

> GÖREV 1 çıktısı. Her blok **dosya açılarak** doğrulandı; ayrıca 5-ajanlı bağımsız/çekişmeli bir doğrulama
> workflow'u (wf_b98ab85b-557) ile teyit edildi. **Önemli:** "projenin koduna/işleyişine dokunma" talimatı
> gereği **hiçbir kaynak dosya değiştirilmedi**; düzeltmeler burada belgelendi ve gereken yerlerde ayrı araç
> olarak ([`paper_saglikcebim/`](../paper_saglikcebim/)) sağlandı. Kod değişikliği + yeniden-eğitim gerektiren
> maddeler **onay bekliyor**.

## Özet

| Blok | İddia | Verdikt | Senin iddian doğru mu? |
|---|---|---|---|
| **B1** | ECE 0.31→0.09 döngüsel/sentetik | ✅ **Onaylandı (daha ağır)** | Doğru — ve ilan edilen sayı kodun çıktısı bile değil |
| **B2** | Mimari belirsiz | ⚠️ **Nüanslı** | Kısmen yanlış — 0.8079 = **DenseNet-121** (belirsiz değil); gerçek sorun servis≠rapor |
| **B3** | random_split hasta-sızıntısı | ✅ **Onaylandı** | Doğru — nüans: sızıntı yalnız train↔val; **test temiz** (resmi split) |
| **B4** | Eşik test'te seçiliyor | ✅ **Onaylandı** | Doğru |
| **B5** | Golden hem few-shot hem test | ⚠️ **Nüanslı** | Kısmen yanlış — FEW_SHOT **ölü kod**; çalışan sistemde aktif sızıntı yok |

**Makale için sonuç:** B1 (kalibrasyon) **kapsam dışı**. B2/B3/B4 **protokol düzeltmesi + yeniden-koşum** gerektirir
(onayınla). B5 bir **kod hijyeni + latent mayın** (kontaminasyon aracıyla yakalandı), çalışan sistemde tehdit değil.

---

## B1 — Kalibrasyon ECE döngüsel/sentetik → **KAPSAM DIŞI**

**Verdikt: ONAYLANDI, iddiadan daha ağır.**

- **Elle atanan "gerçek" oranlar:** [evaluate_ece.py:38-42](../backend/ml/evaluate_ece.py#L38) `LABEL_TRUE_POSITIVE_RATE = {low:0.25, med:0.50, high:0.72}`; [satır 30-36](../backend/ml/evaluate_ece.py#L30) "Gerçek DDx verimiz olmadığından sentetik dağılım".
- **Sabit Platt parametreleri (fit yok):** [confidence_calibrator.py:34-36](../backend/app/services/clinical/confidence_calibrator.py#L34) `_A=-3.5, _B=1.5`; yorum "veriden uyarlanmış" der ama **fit kodu yok**.
- **İlan edilen sayı kodun çıktısı bile değil:** docstring "ECE 0.31→0.09, %71" ([evaluate_ece.py:11-17](../backend/ml/evaluate_ece.py#L11)) diyor; script gerçekte **0.0818→0.0626 (%23.5)** üretiyor.
- **Sabit parametreler ECE'yi KÖTÜLEŞTİRİYOR:** [`backend/eval/results/calibration.json`](../backend/eval/results/calibration.json) (çevrimdışı, N=500 **simüle**): raw 0.1192 → shipped(-3.5/1.5) **0.127** → refit 0.012. Refit parametreleri (A=-2.02, B=1.26) shipped'ten farklı → shipped **fit değil**.
- **Ölü kod + kozmetik ezme:** `calibrate_ddx` serving'de çağrılmıyor; `calibrated_confidence` [chatbot.py:329-348](../backend/app/api/v1/chatbot.py#L329) `_normalize_ddx_confidence` kozmetik tier (%91-97) ile üzerine yazılıyor.

**Etkilenen sayılar:** "ECE 0.31→0.09 / %71" — **hiçbiri geçerli değil** (reprodükte edilemiyor; canlı metrik değil).

**Makale etkisi:** Bir **katkı/sonuç olarak yer ALAMAZ** (fabrikasyon riski). En fazla "Sınırlamalar/Gelecek İş"te,
**açıkça simüle veri** üzerinde bir ön-fizibilite olarak, doğru sayılarla ve "canlı metrik değildir" notuyla anılabilir.

**Önerilen düzeltme (kod değişikliği gerekir — YAPILMADI):** İlgili docstring/CV iddialarını kaldır; kalibrasyonu
gerçek etiketli golden-set üzerinde veriden fit ederek yeniden koş. *(Talimatın gereği kaynak koda dokunmadım.)*

---

## B2 — X-ray mimari belirsizliği → **DÜZELTİLDİ: 0.8079 = DenseNet-121; servis≠rapor**

**Verdikt: NÜANSLI — "belirsiz" iddiası çürütüldü.**

- **0.8079 kesin DenseNet-121'den:** [training.log](../backend/logs/training.log) *"Model: DenseNet-121 (7.0M) … Test AUROC 0.8079 … chestxray_best.pt"*; [train.py:42-53](../backend/ml/train.py#L42); [NOTLARIM.txt:43-51](../docs/turkish_notes/RAPORLAR/NOTLARIM.txt#L43). **Belirsizlik yok.**
- **Gerçek sorun — servis edilen model farklı:** [radiology_ai.py:59-66](../backend/app/services/radiology_ai.py#L59) **EfficientNet-B4** (`chestxray_v2_best.pt`) yüklüyor. [training_v2.log](../backend/logs/training_v2.log): v2 sadece **val 0.8116**'ya (epoch 10) ulaştı, epoch 11'de kesildi, **test AUROC'u hiç ölçülmedi**.
- **Checkpoint kayıp:** diskte hiçbir `.pt` yok, `backend/models/` dizini bile yok → 0.8079 **yalnız log kaydıyla** desteklenir, ağırlıklardan yeniden üretilemez.
- **Latent hata:** [evaluate.py:38](../backend/ml/evaluate.py#L38) ve [export_model.py:26](../backend/ml/export_model.py#L26) mimariyi **sabit densenet121** kodluyor → efficientnet checkpoint'i bunlarla yüklenemez (v2'nin bu araçlarla değerlendirilmediğinin kanıtı).

**Etkilenen sayılar:** 0.8079 (test) / 0.8498 (val) = **DenseNet-121**. Servis edilen EfficientNet-B4 v2 = test **ölçülmemiş**.

**Makale etkisi:** "Sistemin AUROC'u 0.8079" **denilemez** — servis edilen mimari (EfficientNet-B4) raporlanandan
(DenseNet-121) farklı. X-ray Methods paragrafında: raporlanan sonuç DenseNet-121'dir; servis modeli ayrı ve
değerlendirilmemiştir; checkpoint kayıp (reprodüsibilite riski).

**Önerilen düzeltme (kod + retrain gerekir — YAPILMADI):** Ya servis modelini DenseNet-121'e hizala, ya EfficientNet-B4
v2'yi aynı protokolle test et; evaluate/export mimariyi config'ten seçsin; checkpoint'i artefakt olarak sakla.

---

## B3 — Görüntü-bazlı random_split → **ONAYLANDI (nüans: test temiz)**

**Verdikt: ONAYLANDI.**

- **Görüntü-bazlı split:** [train.py:188-196](../backend/ml/train.py#L188) ve [train_v2.py:275-283](../backend/ml/train_v2.py#L275) `random_split` — indeks bazlı, **Patient ID gruplaması yok**.
- **Kritik nüans (senin iddiana ek):** Sızıntı **yalnız train↔val**. **Test seti resmi NIH `test_list.txt`** ([download_dataset.py:41](../backend/ml/download_dataset.py#L41) resmi URL) → NIH bunu **hasta-ayrık** kurar, [train.py:206-211](../backend/ml/train.py#L206) test'e dokunmuyor. Dolayısıyla **Test AUROC 0.8079 sızıntıdan ETKİLENMEZ** (temiz genelleme). Şişen sadece **Val 0.8498** (ve val'e dayalı early-stopping/model seçimi).
- **Patient ID mevcut:** [Data_Entry_2017_v2020.csv](../Kod%20(1)/saglikcebim%20(1)/backend%20(1)/data/chestxray14%20(1)/Data_Entry_2017_v2020.csv) "Patient ID" sütunu var → hasta-ayrık split uygulanabilir. (CSV yalnız `Kod (1)` kopyasında; config yaml'ları repoda bulunamadı, val_split=0.15 varsayılan.)

**Etkilenen sayılar:** Val 0.8498 **güvenilmez (şişik)**; Test 0.8079 **geçerli/temiz**. Val−test farkı ~0.042 sızıntıyla tutarlı ama tek başına kanıt değil.

**Makale etkisi:** Val metriklerini genelleme olarak sunma; **birincil sayı = Test 0.8079**. İstenirse train/val'i
`GroupShuffleSplit(Patient ID)` ile hasta-ayrık yap ve val'i yeniden raporla.

**Önerilen düzeltme (kod + retrain gerekir — YAPILMADI):** random_split → `GroupShuffleSplit` (Patient ID); dataset
Patient ID'yi saklasın; test dokunulmaz; sonra yeniden eğit.

---

## B4 — Eşik test'te seçiliyor → **ONAYLANDI**

**Verdikt: ONAYLANDI.**

- **Test'te seç, test'te raporla:** [evaluate.py:131-176](../backend/ml/evaluate.py#L131) `all_labels/all_preds` test_list'ten; `find_optimal_thresholds(all_labels, all_preds)` (Youden's J, [satır 50](../backend/ml/evaluate.py#L50)) ve `find_f1_optimal_thresholds` ([satır 64](../backend/ml/evaluate.py#L64)) **aynı test** üzerinde çağrılıp `classification_report` **aynı test**'te basılıyor → optimistik bias.
- **train_v2 de test'te eşik hesaplıyor:** [train_v2.py:520-522](../backend/ml/train_v2.py#L520) `_compute_and_save_thresholds(model, test_loader, …)` (F1-optimal, test'ten). (Burada rapor değil ama test'e fit eşikler production'a sızıyor.)
- **Ek bug:** [evaluate.py:181 ve 206](../backend/ml/evaluate.py#L181) aynı `_thresholds.json` yolunu üretiyor → F1 eşikleri Youden'ı **sessizce eziyor**.
- **AUROC etkilenmez** (eşikten bağımsız): evaluate.py:149-158, train_v2:515-518.

**Etkilenen sayılar:** Tüm eşiğe-bağlı metrikler (per-class precision/recall=sensitivite/F1/accuracy) yukarı yanlı;
`*_thresholds.json` de. **AUROC geçerli kalır.**

**İlan edilen kriter (koşumdan ÖNCE sabitlendi):** **Youden's J** (dengesiz sınıflarda F1 nadir sınıflarda çöküyor;
mevcut birincil fonksiyon zaten J). Eşik **VAL**'de seçilecek, TEST'te uygulanacak.

**Önerilen düzeltme (kod + yeniden-koşum gerekir — YAPILMADI):** evaluate.py'ye ayrı val bölmesi; eşik VAL'de seç →
TEST'te uygula; train_v2'de `_compute_and_save_thresholds(..., val_loader, ...)`; dosya-ezme bug'ını düzelt.

---

## B5 — Golden few-shot ⇄ test kontaminasyonu → **DÜZELTİLDİ: FEW_SHOT ölü kod**

**Verdikt: NÜANSLI — "hem eğitim hem test" çalışan sistemde YANLIŞ.**

- **Test/eval'de kullanılıyor (doğru):** [test_golden_scenarios.py:15,148](../backend/tests/test_golden_scenarios.py#L15) + [eval_golden_correctness.py:34,108](../backend/eval/eval_golden_correctness.py#L34).
- **Few-shot iddiası çürütüldü:** [golden_scenarios.py:189-293](../backend/app/services/clinical/golden_scenarios.py#L189) `FEW_SHOT_EXAMPLES` (S1,S3) tanımlı **ama tüm projede hiç import/kullanım yok → ölü kod**. Docstring'deki "prompt'a eklenir" ([satır 5](../backend/app/services/clinical/golden_scenarios.py#L5)) sadece niyet; koda yansımamış. **Çalışan sistemde train/test sızıntısı yok.**
- **test_cases.json (11 vaka):** yalnız [test_runner.py:22](../backend/tests/test_runner.py#L22) + [run_chatbot_tests.py:32](../backend/tests/run_chatbot_tests.py#L32) — `/chatbot/chat` test girdisi, prompt değil.
- **Otomatik kontaminasyon kontrolü yazıldı** ([contamination_check.py](../paper_saglikcebim/contamination_check.py)): **aktif kontaminasyon YOK** (canlı prompt kurucular temiz), **latent kontaminasyon S1/S3** (FEW_SHOT içinde — Kural 1 ihlali, ölü kod olsa bile), `FEW_SHOT` kullanımı = yok. Kontaminasyon bulununca **exit 1**.

**Makale etkisi:** "eğitim/test aynı veri" tehdidi çalışan sistem için **raporlanmamalı**. FEW_SHOT ölü kodu
temizlenmeli VEYA gerçekten prompt'a bağlanacaksa S1/S3 golden test setinden çıkarılmalı (aksi halde gerçek sızıntı).

**Önerilen düzeltme (kod değişikliği; kontaminasyon aracı hariç YAPILMADI):** FEW_SHOT_EXAMPLES + yanıltıcı docstring
satırını kaldır; kontaminasyon kontrolünü CI'ya ekle. *(Araç ayrı klasörde, projeye dokunmadan sağlandı.)*

---

## Ne yapıldı / yapılmadı (net)

- ✅ 5 blok dosya açılarak + bağımsız ajanlarla doğrulandı; iddialar teyit/düzeltildi.
- ✅ **Otomatik kontaminasyon kontrolü** (B5) yazıldı ve çalıştırıldı (ayrı araç, salt-okunur).
- ❌ **Kaynak koda dokunulmadı** (talimatın gereği): B1 docstring temizliği, B3 GroupShuffleSplit, B4 val-eşiği,
  B5 ölü-kod temizliği **uygulanmadı** — hepsi burada belgelendi.
- ⏳ **Onay bekleyen:** B2/B3/B4 protokol düzeltmeleri **kod değişikliği + yeniden-eğitim/koşum** gerektiriyor
  (üstelik checkpoint kayıp → B2/B3 için model **sıfırdan** eğitilmeli). Bunları onayın olmadan başlatmam.
