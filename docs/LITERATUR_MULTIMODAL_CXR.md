# multimodal_cxr â€” LiteratÃ¼r TaramasÄ± (IU X-Ray) â€” v2 (hakem revizyonu iÅŸlenmiÅŸ)

> **Kapsam:** GÃ¶ÄŸÃ¼s rÃ¶ntgeni + serbest-metin radyoloji raporu (IU X-Ray / Indiana OpenI, NLMCXR). Bizim mevcut sonuÃ§larÄ±mÄ±z **yalnÄ±zca sÄ±nÄ±flandÄ±rma** eksenindedir: image-only (EfficientNet-B0) ROC-AUC **0.779**, text-only (ClinicalBERT) **0.995**, late fusion **0.995**, cross-attention (ViT+ClinicalBERT) **0.993**; test **493** Ã¶rnek (**187** normal / **306** anormal). Binary etiket, rapordaki **MeSH major** terimlerinden tÃ¼retilmiÅŸtir. **Rapor Ã¼retimi (RRG) tarafÄ±nda henÃ¼z kendi sonucumuz yoktur** (bkz. Â§5, Â§7 â€” bu, "sÄ±nÄ±flandÄ±rma ile rapor Ã¼retimini ayrÄ± Ã¶lÃ§Ã¼yoruz" iddiasÄ±nÄ±n Ã¶nkoÅŸuludur ve submission Ã¶ncesi kapatÄ±lmalÄ±dÄ±r).
>
> **Raporlama kuralÄ±:** YalnÄ±zca belirli bir yayÄ±na gÃ¼venle atfedilebilen sayÄ±lar verilmiÅŸtir. Tek bir yayÄ±na baÄŸlanamayan deÄŸerler **(doÄŸrulanmalÄ±)** ile iÅŸaretlidir. Bu iÅŸaretin taslakta Ã§ok sÄ±k olmasÄ± bilinÃ§li bir iÃ§-denetim izidir; **nihai bildiride her satÄ±r ya doÄŸrulanÄ±p etiket kaldÄ±rÄ±lmalÄ± ya satÄ±r Ã§Ä±karÄ±lmalÄ±dÄ±r** (hakem K-maddesi). Bizim proje sayÄ±larÄ±mÄ±z harici Ã§alÄ±ÅŸmalarla farklÄ± split/etiket tanÄ±mÄ± nedeniyle **bire bir kÄ±yaslanamaz**.
>
> **Terminoloji dÃ¼zeltmesi (hakem A2):** Harici Ã§alÄ±ÅŸmalarla sayÄ±sal yakÄ±nlÄ±klar bu belgede artÄ±k **"birebir Ã¶rtÃ¼ÅŸme" olarak deÄŸil, "nitel olarak aynÄ± yÃ¶nde (analog)"** olarak ifade edilir. FarklÄ± veri kÃ¼mesi + farklÄ± etiket ÅŸemasÄ± + farklÄ± split arasÄ±ndaki sayÄ± benzerliÄŸi tesadÃ¼fi dÃ¼zeydedir, nedensel deÄŸildir.

---

## 0. YÃ¶netici Ã¶zeti

- **LiteratÃ¼rde ne var:** IU X-Ray ezici Ã§oÄŸunlukla bir **radyoloji rapor Ã¼retimi (RRG)** benchmark'Ä±dÄ±r; fiili standart bÃ¶lÃ¼nme "R2Gen split"tir (~590 test, yalnÄ±zca *findings*). Klasik baseline'larda tipik aralÄ±k: BLEU-4 0.16â€“0.21, METEOR 0.18â€“0.24, ROUGE-L 0.37â€“0.41, CIDEr 0.35â€“0.70. SÄ±nÄ±flandÄ±rma tarafÄ±nda IU'ya Ã¶zgÃ¼ Ã§alÄ±ÅŸma gÃ¶rece azdÄ±r ve etiketi genellikle rapordan (MeSH/NLP araÃ§larÄ±) tÃ¼retir. **RRG SOTA'sÄ± artÄ±k LLM-Ã§aÄŸÄ± Ã¼reticilerine (MAIRA, CheXagent, LLaVA-Rad, Med-PaLM M, RadFM) kaydÄ±** â€” 2024'te donmuÅŸ bir tablo 2026 hakemi iÃ§in "SOTA" sayÄ±lmaz (Â§1).
- **Bizim asÄ±l bulgumuz:** text-only/fusion ~0.99 ile image-only 0.779 arasÄ±ndaki uÃ§urum bir baÅŸarÄ± deÄŸil, **etiket sÄ±zÄ±ntÄ±sÄ± (label leakage) / shortcut learning** imzasÄ±dÄ±r. Etiket rapordan tÃ¼retilip aynÄ± rapor girdi olarak verildiÄŸinde model patolojiyi deÄŸil, etiketin dilsel/semantik kaynaÄŸÄ±nÄ± okur.
- **En gÃ¼Ã§lÃ¼ ANALOG (omurga deÄŸil):** arXiv:2607.13800 (Shahid & Iqbal, 2026) tam rapor metniyle AUROC **0.979 (doÄŸrulanmalÄ±)**, yalnÄ±z gÃ¶rÃ¼ntÃ¼ **0.643â€“0.694 (doÄŸrulanmalÄ±)**, meÅŸru Indication+gÃ¶rÃ¼ntÃ¼ **0.780 (doÄŸrulanmalÄ±)** raporlar. **Ancak bu, IU deÄŸil ReXGradient-160K + CheXbert etiketiyle, hakemsiz ve Ã§ok taze (2026-07) bir Ã¶n-baskÄ±dÄ±r.** Bu yÃ¼zden tablo omurgasÄ± deÄŸil, **destekleyici analoji** olarak kullanÄ±lÄ±r; ana iddia kendi verimizde bir ablasyonla kanÄ±tlanmalÄ±dÄ±r (Â§7).
- **KatkÄ±mÄ±zÄ±n Ã§ekirdeÄŸi (dÃ¼rÃ¼st delta):** SÄ±zÄ±ntÄ±-farkÄ±nda protokolÃ¼n *kavramsal* Ã§ekirdeÄŸi (indication vs findings ayrÄ±mÄ±, fÃ¼zyon tasarÄ±mÄ±, hedef-terim maskeleme) **zaten 2607.13800'de yayÄ±nlanmÄ±ÅŸtÄ±r** (hakem B). Bizim katkÄ±mÄ±z protokolÃ¼ *icat etmek* deÄŸil, **bilinen mekanizmanÄ±n henÃ¼z test edilmemiÅŸ `IU X-Ray + MeSH-tÃ¼revi binary etiket + dÃ¼ÅŸÃ¼k-kaynaklÄ± TÃ¼rkÃ§e hasta-yÃ¶nelimli` kurulumunda ilk kez, kendi verisinde ablasyonla gÃ¶sterilmesidir.**
- **Ã–ncelik iddialarÄ± KAPALI:** (i) "Ä°lk TÃ¼rkÃ§e CXR rapor Ã¼retimi" â€” **Model-SEY** (Diagnostics 2025) kapatÄ±yor. (ii) "SÄ±zÄ±ntÄ±-protokolÃ¼ icadÄ±" â€” arXiv:2607.13800 bÃ¼yÃ¼k Ã¶lÃ§Ã¼de kapatÄ±yor. KatkÄ± bu iki kÄ±sÄ±t aÃ§Ä±kÃ§a kabul edilerek konumlanÄ±r.
- **Bildiri mi SCI mi:** Mevcut haliyle (standart mimariler + tek 6GB GPU) Ã§alÄ±ÅŸma **hakemli bir bildiri iÃ§in uygundur** â€” ancak Â§7'deki **en az bir tamamlanmÄ±ÅŸ yapÄ±cÄ± deney (MeSH-redaksiyon ablasyonu + fiilen koÅŸulmuÅŸ indication-only fÃ¼zyon)** submission Ã¶ncesi zorunludur; yoksa "negatif sonuÃ§ bile eksik kanÄ±tlÄ±" eleÅŸtirisi gelir (hakem J). SÄ±zÄ±ntÄ± dÃ¼zeltilip, en az bir RRG baseline'Ä± Ã¼retilip, dÄ±ÅŸ doÄŸrulama (MIMIC-CXR) eklenirse **orta-seviye SCI-E** gerÃ§ekÃ§i olur. Q1 tÄ±bbi gÃ¶rÃ¼ntÃ¼leme (TMI, MedIA) bu donanÄ±mla **hedeflenmemelidir.**

---

## 1. IU X-Ray rapor Ã¼retimi â€” klasik R2Gen-split baseline'larÄ± (+ LLM-Ã§aÄŸÄ±)

**BaÅŸlÄ±k dÃ¼zeltmesi (hakem F):** Bu tablo bir "SOTA" tablosu deÄŸil, **klasik R2Gen-split baseline manzarasÄ±dÄ±r.** 2026 iÃ§in gerÃ§ek SOTA LLM-Ã§aÄŸÄ± Ã¼reticileridir (aÅŸaÄŸÄ±da ayrÄ± alt-bÃ¶lÃ¼m). TÃ¼m satÄ±rlar aksi belirtilmedikÃ§e **R2Gen split** (Ã§alÄ±ÅŸma dÃ¼zeyinde ~70/10/20, ~590 test, yalnÄ±zca *findings*) iÃ§indir. **SayÄ±lar yalnÄ±zca aynÄ± split iÃ§inde kÄ±yaslanabilir.** "â€”" = tabloda raporlanmamÄ±ÅŸ (0 varsaymayÄ±n).

| Model | YÄ±l | Venue | BLEU-4 | METEOR | ROUGE-L | CIDEr |
|---|---|---|---|---|---|---|
| CoAtt (R2Gen-split'te yeniden Ã¼retilen, *anladÄ±ÄŸÄ±mÄ±z kadarÄ±yla*) | 2018 | ACL | 0.154 | â€” | 0.369 | â€” |
| R2Gen (memory-driven Transformer) | 2020 | EMNLP | 0.165 | 0.187 | 0.371 | â€” |
| R2GenCMN | 2021 | ACL-IJCNLP | 0.170 | 0.191 | 0.375 | â€” |
| PPKED | 2021 | CVPR | 0.168 | 0.190 (bazÄ± tablolarda 0.187) | 0.376 | 0.351 |
| XProNet | 2022 | ECCV | 0.199 | 0.220 | 0.411 | 0.359 *(doÄŸrulanmalÄ±)* |
| KiUT | 2023 | CVPR | 0.185 | **0.242** | 0.409 | â€” |
| METransformer | 2023 | CVPR | 0.172 | 0.192 | 0.380 | 0.435 |
| DCL | 2023 | CVPR | 0.163 | 0.193 | 0.383 | 0.586 |
| CvT2DistilGPT2 (a) R2Gen-split (repo) | 2023 | Artif. Intell. Med. | 0.175 | 0.200 | 0.376 | **0.694** |
| CvT2DistilGPT2 (b) makalenin kendi split'i | 2023 | Artif. Intell. Med. | 0.127 | 0.155 | 0.286 | 0.389 |
| R2GenGPT (LLaMA-7B, frozen) | 2023 | Meta-Radiology | 0.161 | 0.219 | 0.376 | 0.542 |
| Token-Mixer | 2024 | IEEE TMI *(venue/yÄ±l doÄŸrulanmalÄ±)* | 0.190 | 0.208 | 0.402 | 0.482 |
| R2GenCSR-Qwen (retrieval + LLM) â€” **IU R2Gen-split, hakemsiz preprint** | 2024 | arXiv | **0.206** | 0.215 | 0.401 | 0.579 |

**Tam BLEU-1..3 (elde olan satÄ±rlar):** R2Gen 0.470/0.304/0.219 Â· R2GenCMN 0.475/0.309/0.222 Â· PPKED 0.483/0.315/0.224 Â· CoAtt 0.455/0.288/0.205 Â· XProNet 0.525/0.357/0.262 Â· KiUT 0.525/0.360/0.251 Â· METransformer 0.483/0.322/0.228 Â· CvT2DistilGPT2(a) 0.473/0.304/0.224 Â· R2GenGPT 0.465/0.299/0.214 Â· Token-Mixer 0.483/0.338/0.250 Â· R2GenCSR-Qwen 0.514/0.351/0.262.

**Yorumlar (hakem-savunmalÄ±, kaynak-yumuÅŸatÄ±lmÄ±ÅŸ):**
- **"M2TR = R2Gen":** *AnladÄ±ÄŸÄ±mÄ±z kadarÄ±yla* "memory-driven Transformer" (M2TR) ayrÄ± bir model deÄŸil R2Gen'in kendisidir (B4 0.165, RG-L 0.371); tabloda tek satÄ±r olarak alÄ±nmÄ±ÅŸtÄ±r. Nihai metinde bu eÅŸitleme ya birincil kaynakla desteklenmeli ya "(anladÄ±ÄŸÄ±mÄ±z kadarÄ±yla)" ile yumuÅŸatÄ±lmalÄ±dÄ±r (hakem K).
- **Split her ÅŸeyi deÄŸiÅŸtirir:** CoAtt orijinali (Jing 2018, kendi split'i) ~BLEU-1 0.517 / CIDEr ~0.327 gibi yÃ¼ksek deÄŸerler verir; R2Gen-split'te yeniden Ã¼retilince B4 0.154'e dÃ¼ÅŸer *(bu yeniden-Ã¼retim atfÄ± kaynakla teyit edilmeli)*. CvT2DistilGPT2 iki split arasÄ±nda B4 0.175 â†” 0.127, CIDEr 0.694 â†” 0.389 oynar. Bu yÃ¼zden **kendi RRG sayÄ±larÄ±mÄ±zÄ± raporlarken split ve test bÃ¼yÃ¼klÃ¼ÄŸÃ¼nÃ¼ (~590 vs bizim 493) aÃ§Ä±kÃ§a yazmalÄ±yÄ±z.**
- **CIDEr Ã§ok deÄŸiÅŸkendir:** DCL B4 dÃ¼ÅŸÃ¼k (0.163) olsa da CIDEr 0.586; CvT2DistilGPT2 CIDEr 0.694. Tek metrikle SOTA iddiasÄ± risklidir.
- **R2GenCSR-Qwen 0.206'yÄ± tablonun zirvesine koymayÄ±n gibi okunmasÄ±n:** bu deÄŸer **IU R2Gen-split** (MIMIC deÄŸil) ve **hakemsiz preprint**tir; kÄ±yas satÄ±r iÃ§inde bu etiketle sunulmalÄ±dÄ±r (hakem K).

### 1.1 LLM-Ã§aÄŸÄ± rapor Ã¼reticileri (2024â€“2025) â€” "SOTA" baÅŸlÄ±ÄŸÄ±nÄ±n gerÃ§ek sahibi

2026 hakemi klasik R2Gen tablosunu tek baÅŸÄ±na yetersiz bulur. AÅŸaÄŸÄ±daki sistemler **farklÄ± Ã¶lÃ§ek, veri (Ã§oÄŸunlukla MIMIC-CXR) ve protokol** kullandÄ±ÄŸÄ±ndan IU R2Gen-split ile **doÄŸrudan kÄ±yaslanmamalÄ±dÄ±r**; manzarayÄ± tamamlamak iÃ§in listelenir (kesin metrikler **belirsiz / doÄŸrulanmalÄ±**):

- **MAIRA-1 / MAIRA-2** (Microsoft, 2023/2024; MAIRA-2 arXiv:2406.04449) â€” grounded RRG, Ã§oÄŸunlukla MIMIC-CXR.
- **CheXagent** (Stanford, 2024; arXiv:2401.12208) â€” CXR-foundation VLM; CheXbench deÄŸerlendirmesi.
- **LLaVA-Rad** (Microsoft, 2024; arXiv:2403.08002) â€” hafif, MIMIC odaklÄ±.
- **Med-PaLM M** (Google, 2023; arXiv:2307.14334) â€” genelci tÄ±bbi Ã§ok-gÃ¶revli.
- **RadFM** (2023; arXiv:2308.02463) â€” radyoloji foundation modeli.

**Aksiyon:** Kendi Ã§alÄ±ÅŸmamÄ±z bu Ã¶lÃ§ekte rekabet etmez ve etmemelidir; bu satÄ±r sadece "alan LLM'lere kaydÄ±, biz standart mimarilerle mÃ¼tevazÄ± bir kurulum sunuyoruz" konumunu dÃ¼rÃ¼stÃ§e kurar.

---

## 2. IU/OpenI sÄ±nÄ±flandÄ±rma Ã§alÄ±ÅŸmalarÄ± + etiket tÃ¼retme standartlarÄ±

### 2.1 Etiket tÃ¼retmenin fiili standartlarÄ± (hakem F â€” argÃ¼manÄ±n merkezinde, taslaktan eksikti)

MeSH/NLP-tÃ¼revi etiketleme argÃ¼manÄ±mÄ±zÄ±n tam merkezinde olan bu araÃ§lar taslakta **yoktu**; eklenmiÅŸtir:

| AraÃ§/Etiketleyici | YÄ±l | Venue | Load-bearing rol |
|---|---|---|---|
| **NegBio** (Peng et al.) | 2018 | AMIA Summits Transl. Sci. | ChestX-ray14/OpenI etiketlerinde negasyon+belirsizlik Ã§Ä±karÄ±mÄ±; NLP-tÃ¼revi etiket gÃ¼rÃ¼ltÃ¼sÃ¼nÃ¼n fiili kaynaÄŸÄ± |
| **CheXpert labeler** (Irvin et al.) | 2019 | AAAI | 14-gÃ¶zlem kural-tabanlÄ± etiketleyici; ~224,316 gÃ¶rÃ¼ntÃ¼/65,240 hasta |
| **CheXbert** (Smit et al.) | 2020 | EMNLP | BERT-tabanlÄ± otomatik etiketleyici; RRG klinik-etkinlik metriklerinin (F1-CheXbert) temeli |
| **ChestX-ray8/14** (Wang et al.) | 2017 | CVPR | NLP-tÃ¼revi etiket; 112,120 frontal gÃ¶rÃ¼ntÃ¼/30,805 hasta |

**Neden Ã¶nemli:** Bizim "MeSH-major terimlerinden binary etiket tÃ¼retme â†’ sÄ±zÄ±ntÄ±" argÃ¼manÄ±mÄ±z, bu literatÃ¼rdeki **NLP-tÃ¼revi etiket gÃ¼rÃ¼ltÃ¼sÃ¼/dÃ¶ngÃ¼selliÄŸi** tartÄ±ÅŸmasÄ±nÄ±n doÄŸrudan devamÄ±dÄ±r. Etiket tÃ¼retme kuralÄ±mÄ±z (Â§8) bu standartlarla kÄ±yaslanmalÄ±dÄ±r.

### 2.2 Image-only sÄ±nÄ±flandÄ±rma temeli (hakem F â€” CheXNet eksikti)

- **CheXNet** (Rajpurkar et al., 2017; arXiv:1711.05225) â€” ChestX-ray14 Ã¼zerinde 121-katmanlÄ± DenseNet; **image-only CXR sÄ±nÄ±flandÄ±rmanÄ±n kanonik referansÄ±**. Bizim image-only 0.779'umuzu literatÃ¼rde konumlandÄ±rmak iÃ§in doÄŸal atÄ±f. PnÃ¶moni/14-patoloji AUC deÄŸerleri **(doÄŸrulanmalÄ±)** â€” kanonik olarak radyolog-seviyesi iddiasÄ±, ort. AUC ~0.84 mertebesinde *(sÃ¼rÃ¼me baÄŸlÄ±, doÄŸrulanmalÄ±)*.

### 2.3 IU/OpenI'ye Ã¶zgÃ¼ sÄ±nÄ±flandÄ±rma + sÄ±zÄ±ntÄ± farkÄ±ndalÄ±ÄŸÄ±

| Ã‡alÄ±ÅŸma | YÄ±l | Venue | Veri | Metin (text-only) | GÃ¶rÃ¼ntÃ¼ (image-only) | SÄ±zÄ±ntÄ± ele alÄ±nÄ±yor mu? |
|---|---|---|---|---|---|---|
| **JMIR Formative Res. (e77482)** â€” *"Explainable AI-Driven Analysis of Radiology Reports Using Text and Image Data"* â€” **yazar atfÄ± orijinal kÃ¼nyeden doÄŸrulanmalÄ± (taslaktaki "Zamir/Khan" TEYÄ°T EDÄ°LMEDÄ°)** | 2025 | JMIR Formative Research | IU X-Ray, ~3169 rapor (2535/634), ~6471 gÃ¶rÃ¼ntÃ¼; binary, MeSH-tÃ¼revi etiket | LLaMA-3.1 acc **98%** / macro-F1 98% (weighted 99%); T5 97%; GPT-2/XLNet 96% *(doÄŸrulanmalÄ±)* | DenseNet169/121 acc **84%** / macro-F1 82% *(doÄŸrulanmalÄ±)* | **AÃ§Ä±k bir tanÄ± olarak ele almÄ±yor** (bu bir XAI/aÃ§Ä±klanabilirlik makalesidir; attention/shortcut'a deÄŸmiÅŸ olabilir â€” "hiÃ§ tartÄ±ÅŸmÄ±yor" DEÄÄ°L) |
| arXiv:2607.13800 (Shahid & Iqbal) | 2026 | arXiv (Ã¶n-baskÄ±, hakemsiz, taze) | **ReXGradient-160K** (IU deÄŸil), CheXbert etiketi | Tam rapor AUROC **0.979** / AUPRC 0.836 *(doÄŸrulanmalÄ±)* | 2 gÃ¶rÃ¼ntÃ¼ macro AUROC **0.694** *(doÄŸrulanmalÄ±)* | **Evet** (report-label circularity, hedef-terim maskeleme) |
| TieNet (Wang et al.) | 2018 | CVPR | ChestX-ray14 + OpenI | Rapor gÃ¶mme eklenince ort. **+~6% AUC** *(doÄŸrulanmalÄ±)* | OpenI ort. AUC >0.9 (per-sÄ±nÄ±f belirsiz) | KÄ±smen (ima) |
| Xue & Huang | 2019 | IPMI | IU (RRG Ã¶n-eÄŸitim) + ChestX-ray14 (sÄ±nÄ±flandÄ±rma) | â€” | ChestX-ray14'te iyileÅŸme, AUC **belirsiz** | HayÄ±r (sÄ±nÄ±flandÄ±rma IU'da DEÄÄ°L) |
| Wang et al. â€” Caveats | 2019 | arXiv (MIDL) | 1000 CXR + rapor | â€” | â€” | Etiket **gÃ¼rÃ¼ltÃ¼sÃ¼** (algÄ±lananâ‰ raporlanan) |
| Drozdov et al. | 2020 | PLOS ONE | NHS Glasgow (IU DEÄÄ°L) | BiLSTM+attn F1 **0.94** iÃ§ / **0.90** dÄ±ÅŸ; unsup. AUC 0.89/0.94 | â€” | HayÄ±r (metin problemi kolay) |

**SonuÃ§ (hakem A3 uyarÄ±nca yumuÅŸatÄ±lmÄ±ÅŸ):** En yakÄ±n analog olan **JMIR 2025 (e77482)** kurulumumuzu neredeyse tekrarlÄ±yor â€” aynÄ± IU verisi, aynÄ± binary MeSH etiketi, aynÄ± metin(~0.98)/gÃ¶rÃ¼ntÃ¼(~0.84) uÃ§urumu (bizde 0.995 vs 0.779) â€” fakat **sÄ±zÄ±ntÄ±yÄ± aÃ§Ä±k bir tanÄ± olarak ele almÄ±yor** (bir XAI makalesi olduÄŸundan attention'a deÄŸmiÅŸ olabilir; metni okuyup bu ifade nihai hale getirilmeli). Bu, **IU-Ã¶zelinde aÃ§Ä±k bir literatÃ¼r boÅŸluÄŸudur.** "HiÃ§ tartÄ±ÅŸan yok" gibi mutlak iddiadan kaÃ§Ä±nÄ±p **"IU-Ã¶zelinde aÃ§Ä±k bir sÄ±zÄ±ntÄ± tanÄ±sÄ± olarak nadiren ele alÄ±nÄ±yor"** demek daha gÃ¼venlidir.

**YanlÄ±ÅŸ-atÄ±f uyarÄ±larÄ±:** GAN one-class "abnormal CXR" AUC 0.841 (Tang 2019) **NIH'dir, IU deÄŸil.** "Automated abnormality" AUC 0.9824 (npj Digital Medicine 2020) **Ã¶zel veridir, IU deÄŸil.** Xue & Huang sÄ±nÄ±flandÄ±rmasÄ± **ChestX-ray14'tedir.** "BERT/DistilBERT/XLNet ile text-only AUC 0.97â€“0.99" **tek bir yayÄ±na atfedilmemeli (doÄŸrulanmalÄ±).**

---

## 3. Etiket sÄ±zÄ±ntÄ±sÄ± & shortcut learning â€” bulgumuzun literatÃ¼r Ã§erÃ§evesi

| Ã‡alÄ±ÅŸma | YÄ±l | Venue | Load-bearing bulgu |
|---|---|---|---|
| Geirhos et al. â€” Shortcut learning | 2020 | Nature Machine Intelligence 2(11):665-673 | Kavramsal Ã§erÃ§eve; "en az Ã§aba" ilkesi; i.i.d.'de yÃ¼ksek, OOD'de Ã§Ã¶kÃ¼ÅŸ (sayÄ±sal metrik yok) |
| Kapoor & Narayanan â€” Leakage & reproducibility | 2023 | Patterns 4(9):100804 | 8-tipli leakage taksonomisi; **294 makale / 17 disiplin**; "illegitimate feature leakage" bizim durumumuz; "model info sheet" Ã¶nerisi |
| Zech et al. â€” Variable generalization | 2018 | PLOS Medicine 15(11):e1002683 | 158,323 CXR (NIH 112,120 / Mount Sinai 42,396 / **Indiana 3,807**); hastane saptama ~**99.95â€“99.98%**; 5 karÅŸÄ±laÅŸtÄ±rmanÄ±n 3'Ã¼nde dÄ±ÅŸ performans dÃ¼ÅŸÃ¼k *(iÃ§/dÄ±ÅŸ AUC tam deÄŸerleri doÄŸrulanmalÄ±)* |
| DeGrave et al. â€” COVID shortcuts | 2021 | Nature Machine Intelligence 3(7):610-619 | Model patoloji yerine confound'a bakÄ±yor; dÄ±ÅŸarÄ±da tahmin gÃ¼cÃ¼nÃ¼n ~**yarÄ±sÄ±** kayboluyor; laterality swap p<0.01 *(doÄŸrulanmalÄ±)* |
| Oakden-Rayner et al. â€” Hidden Stratification | 2020 | CHIL 2020, 151-159 | PnÃ¶motoraks genel AUC **0.87**; drenli **0.94**, drensiz **0.77**; ~80% dren iÃ§eriyor *(ikincil Ã¶zet â€” doÄŸrulanmalÄ±)* |
| Rafferty & Rajan â€” CXR dataset limitations | 2025 | arXiv:2509.15107 | "Evaluation circularity" terimini doÄŸrudan kullanÄ±r; ÅŸemsiye atÄ±f |
| Dancette et al.; VQA language-prior | 2021 | ICCV (arXiv:2104.03149) | Unimodal "blind" baseline'Ä±n multimodal'e yaklaÅŸmasÄ± = shortcut'Ä±n **yerleÅŸik tanÄ±sÄ±** |
| **Site/hastane sÄ±zÄ±ntÄ±sÄ± (cross-hospital feature leakage)** â€” hakem-Ã¶nerisi | 2026? | arXiv:2604.00263 *(kÃ¼nye doÄŸrulanmalÄ±)* | Kurum-Ã¶zgÃ¼ Ã¶zelliklerin sÄ±zmasÄ±; bizim MeSH-etiket sÄ±zÄ±ntÄ±mÄ±za tamamlayÄ±cÄ± |
| **"Mask of truth" (bÃ¶lge-duyarlÄ±lÄ±k)** â€” hakem-Ã¶nerisi | 2024 | arXiv:2412.04030 *(kÃ¼nye doÄŸrulanmalÄ±)* | Maskeleme sonrasÄ± kalan performans â†’ semantik/konfound sÄ±zÄ±ntÄ± tanÄ±sÄ± |

**KatkÄ±ya Ã§evirme (hakem B & D uyarÄ±nca yeniden konumlandÄ±rÄ±lmÄ±ÅŸ):**
1. **Leakage-aware deÄŸerlendirme protokolÃ¼ â€” Ä°CAT DEÄÄ°L, UYGULAMA:** SÄ±nÄ±flandÄ±rma ile rapor Ã¼retimini ayrÄ± test etme ve rapor-tÃ¼revi etiketle rapor-girdisini eÅŸleÅŸtirmeme fikri **arXiv:2607.13800'de zaten var.** Bizim delta'mÄ±z: bu bilinen protokolÃ¼n **IU X-Ray + MeSH binary etiket + TÃ¼rkÃ§e hasta-yÃ¶nelimli** ortamÄ±nda **kendi verimizde ablasyonla ilk kez gÃ¶sterilmesi** (Â§7).
2. **Unimodal fark = teÅŸhis metriÄŸi â€” KOÅULLU (hakem D):** text-only(0.995) âˆ’ image-only(0.779) farkÄ± **tek baÅŸÄ±na sÄ±zÄ±ntÄ± kanÄ±tlamaz**; yÃ¼ksek metin AUC'si metnin *meÅŸru* olarak daha bilgilendirici olmasÄ±ndan da doÄŸabilir. Bu fark ancak **"etiket metinden tÃ¼retildiÄŸinde"** nedensel Ã¶nkoÅŸuluyla sÄ±zÄ±ntÄ± tanÄ±sÄ±dÄ±r. Bunu "yeni metrik" deÄŸil, **VQA blind-baseline tanÄ±sÄ±nÄ±n bu gÃ¶reve taÅŸÄ±nmasÄ±** olarak sunuyoruz.
3. **DÃ¼rÃ¼st tanÄ± temeli:** GerÃ§ek tanÄ± sinyali yalnÄ±zca image-only **0.779**'dur; 0.99 "sahte Ã¼stÃ¼nlÃ¼k"tÃ¼r â€” ancak bu Â§7'de kendi verimizde gÃ¶sterilmelidir, sadece retorikle deÄŸil.

**Kritik uyarÄ±:** Bizim spesifik kurulumumuzu (IU binary, 0.995 vs 0.779) bire bir raporlayan bir yayÄ±n yoktur; sayÄ±mÄ±z Ã¶zgÃ¼ndÃ¼r. Ancak **gÃ¶zlenen mekanizma** iyi belgelenmiÅŸtir. "LiteratÃ¼rde aynÄ± sonuÃ§ var" DEMEYÄ°N; **"aynÄ± mekanizma/kalÄ±p belgeli"** deyin. DÃ¶ngÃ¼sellik teÅŸhisi bizim kendi analizimizdir â€” ve **analiz = deney olmalÄ±dÄ±r** (Â§7), retorik deÄŸil.

---

## 4. Multimodal fÃ¼zyonun meÅŸruiyeti + gÃ¶rÃ¼ntÃ¼-dil Ã¶n-eÄŸitim

**Temel ilke:** Bir CXR raporunun **Findings/Impression** bÃ¶lÃ¼mleri radyolog gÃ¶rÃ¼ntÃ¼yÃ¼ OKUDUKTAN SONRA yazÄ±lÄ±r â†’ girdi olarak verilirse etiketin dilsel/semantik kaynaÄŸÄ± modele sunulur (**post-hoc report leakage**). **Indication** (istem gerekÃ§esi/klinik Ã¶ykÃ¼) gÃ¶rÃ¼ntÃ¼ yorumundan Ã–NCE mevcuttur â†’ meÅŸru girdidir.

| Ã‡alÄ±ÅŸma | YÄ±l | Veri | Anahtar sayÄ±lar |
|---|---|---|---|
| arXiv:2607.13800 â€” **destekleyici analog (omurga DEÄÄ°L)** | 2026 | ReXGradient-160K, 15,000 Ã§alÄ±ÅŸma (12,253/1,398/1,349) | YalnÄ±z birincil gÃ¶rÃ¼ntÃ¼ **0.643**; iki gÃ¶rÃ¼ntÃ¼ **0.694**; yalnÄ±z Indication **0.749**; iki gÃ¶rÃ¼ntÃ¼+Indication **0.780**; SectionGuard-MI 0.783; DeepSets+Indication 0.787; **Findings+Impression 0.979**; hedef-terim maskeleme AUROC'u ~**0.005** dÃ¼ÅŸÃ¼rÃ¼r â†’ sÄ±zÄ±ntÄ± **semantik**, sÃ¶zcÃ¼ksel deÄŸil. **TÃœM DEÄERLER doÄŸrulanmalÄ±; hakemsiz, taze preprint** |
| Indication as Prior Knowledge | 2022 | MIMIC-CXR | micro AUROC: image-only **84.4** â†’ Ã¶nceki multimodal SOTA 86.0 â†’ **Indication+gÃ¶rÃ¼ntÃ¼ 87.8** (~+3.4 puan **meÅŸru** kazanÃ§) *(doÄŸrulanmalÄ±)* |
| Auxiliary Patient Data / Structural Entities (2406.13181, 2405.14905) | 2024 | MIMIC-CXR / IU | Indication girdisi RRG'de klinik doÄŸruluÄŸu artÄ±rÄ±r; kesin metrikler **belirsiz** |
| Fixed-Budget PEFT, frozen encoders (2512.21508) | 2025 | CheXpert | Indication meÅŸru; Findings/Impression yalnÄ±z "leakage kontrolÃ¼". SayÄ±lar **belirsiz** |

### 4.1 GÃ¶rÃ¼ntÃ¼-dil Ã¶n-eÄŸitim ekseni (hakem F â€” tamamen eksikti)

"Metin ne zaman meÅŸru yardÄ±m eder" tartÄ±ÅŸmasÄ± bunlarsÄ±z yarÄ±mdÄ±; eklendi (kesin sayÄ±lar **doÄŸrulanmalÄ±**):

- **ConVIRT** (Zhang et al., 2020; arXiv:2010.00747, â†’ MLHC 2022) â€” eÅŸli gÃ¶rÃ¼ntÃ¼-metin kontrastif Ã¶n-eÄŸitim; etiketsiz raporla gÃ¶rsel temsil Ã¶ÄŸrenme.
- **GLoRIA** (Huang et al., 2021; ICCV) â€” global-lokal Ã§ok-modlu temsil; etiket-verimli tanÄ±ma.
- **CheXzero** (Tiu et al., 2022; Nature Biomedical Engineering) â€” etiketsiz CXR'den **zero-shot** patoloji tespiti; radyolog-seviyesi performans iddiasÄ±, ort. AUC ~**0.889 (doÄŸrulanmalÄ±)**.

**Neden Ã¶nemli:** Bu eksen, "rapor metni bir modele meÅŸru ÅŸekilde nasÄ±l yardÄ±m eder" sorusunun kanonik cevabÄ±dÄ±r (etiket sÄ±zdÄ±rmadan, temsil Ã¶ÄŸrenerek). Bizim indication-only fÃ¼zyon Ã¶nerimiz (Â§7) bu literatÃ¼rle Ã§erÃ§evelenmelidir.

**Analoji (hakem A2 uyarÄ±nca â€” "birebir" deÄŸil):** 2607.13800'Ã¼n Findings+Impression **0.979**'u bizim text-only/fusion **0.995**'imizle **nitel olarak aynÄ± yÃ¶ndedir** (yÃ¼ksek, sÄ±zÄ±ntÄ±-ÅŸÃ¼pheli); meÅŸru Indication+gÃ¶rÃ¼ntÃ¼ **0.780**'i bizim image-only **0.779**'umuzla **nitel olarak aynÄ± yÃ¶ndedir** (dÃ¼ÅŸÃ¼k, dÃ¼rÃ¼st tanÄ± seviyesi). Bu **nedensel bir Ã¶rtÃ¼ÅŸme deÄŸil, aynÄ± mekanizmanÄ±n farklÄ± veride benzer izidir.**

**Fusion sonuÃ§larÄ±mÄ±zÄ± kurtarma seÃ§enekleri:**
1. Mevcut ~0.99'larÄ± aÃ§Ä±kÃ§a **"leakage upper-bound / kontrol"** olarak etiketle (silme, teÅŸhir et).
2. FÃ¼zyonu **yalnÄ±zca Indication** metniyle yeniden Ã§alÄ±ÅŸtÄ±r (Â§7'de fiilen koÅŸulmalÄ±).
3. Indication yoksa metinden **patoloji/negasyon terimlerini redakte** et (2512.21508 stratejisi) â€” semantik sÄ±zÄ±ntÄ± devam edebilir.

**IU'ya Ã¶zgÃ¼ risk (hakem G â€” daha sert):** OpenI/IU raporlarÄ±nda Indication alanÄ± **sÄ±k boÅŸ/kÄ±sa ve `XXXX` maskeli**; ayrÄ±ca MeSH etiketi **TÃœM rapordan** tÃ¼retildiÄŸi iÃ§in indication-only girdinin bile etiketle **dolaylÄ± korelasyon** taÅŸÄ±masÄ± muhtemeldir. Yani "+3 puanlÄ±k meÅŸru kazanÃ§" IU'da **garanti DEÄÄ°L**; bu bir "aÃ§Ä±k hipotez" deÄŸil, **yÃ¼ksek baÅŸarÄ±sÄ±zlÄ±k riski taÅŸÄ±yan bir hipotezdir** ve Ã¶yle Ã§erÃ§evelenmelidir â€” aksi halde hakem naif bulur. (TÃ¼m arXiv Ã¶n-baskÄ± sayÄ±larÄ± hakemsizdir; kullanmadan Ã¶nce orijinal tablodan doÄŸrulanmalÄ±dÄ±r.)

---

## 5. TÃ¼rkÃ§e tÄ±bbi NLP & rakip sistemler â€” dÃ¼rÃ¼st katkÄ± konumlandÄ±rmasÄ±

| Ã‡alÄ±ÅŸma | YÄ±l | Venue | TÃ¼rkÃ§e? | Load-bearing iÃ§erik |
|---|---|---|---|---|
| **Model-SEY** (**UÃ§an, Kaya, Kaya**) | 2025 | Diagnostics (MDPI), **10.3390/diagnostics15141805** | **Evet** | **AynÄ±** IU X-Ray + **ElazÄ±ÄŸ Fethi Sekin** + Swin encoder + cosmosGPT decoder. **BaÅŸ yazar Murat UÃ§an â€” Dicle Ãœniv.; kurum Dicle + FÄ±rat ORTAK** (taslaktaki "FÄ±rat Ãœniv. yazarlarÄ±" Ã§erÃ§evesi eksik/yanÄ±ltÄ±cÄ±ydÄ±). BLEU-1 **0.6412**, BLEU-2 0.5335, BLEU-3 **0.4395**; **BLEU-4 de 0.4395 olarak listelenmiÅŸ â€” bu neredeyse kesinlikle Ã§ift-basÄ±m/hata; kÄ±yas iÃ§in KULLANMA (kaynakta hatalÄ± gÃ¶rÃ¼nÃ¼yor).** YalnÄ±zca rapor Ã¼retimi, sÄ±nÄ±flandÄ±rma yok |
| IHRAS | 2025 | Bioengineering 12(8):795 | HayÄ±r (Ä°ngilizce/NIH) | NIH ChestX-ray14, 50,133 gÃ¶rÃ¼ntÃ¼. Binary normal/anormal **F1 0.83** (P 0.93, R 0.74); 14-etiket F1 0.34 (eÅŸik 0.55); LLM-judge: Faithfulness 0.99, Hallucination 0.00, Answer Relevancy 0.91, Prompt Alignment 0.86 |
| BioBERTurk | 2023 | J. Healthcare Informatics Research | Evet | BERTurk Ã¼zerine biyomedikal continual pre-training; mBERT/baseline'lardan anlamlÄ± iyi (kesin F1 **belirsiz**) |
| TurkMedNLI | 2025 | PeerJ Computer Science | Evet | Ä°lk TÃ¼rkÃ§e tÄ±bbi NLI (Ã§eviri ile). BERTurk **75.17%** (norm. 76.30); BioBERTurk **75.59%** (norm. 72.29) |
| cosmosGPT | 2024 | arXiv 2404.17336 / INISTA | Evet | TÃ¼rkÃ§e tek-dilli GPT (Model-SEY decoder'Ä±); benchmark skorlarÄ± **belirsiz** |
| TÃ¼rkÃ§e Radyoloji NER | 2025 | Diagnostic and Interventional Radiology | Evet | 1,056 sentetik rapor, DYGIE++; **NER F1 80.1**, en iyi BioBERTurk |
| TÃ¼rkÃ§e Ultrason SadeleÅŸtirme (GÃ¼neÅŸ) | 2024 | European J. of Therapeutics 30(5) | Evet | 50 kurgusal bulgu; metinâ†’metin. Likert top-3 4.7â€“4.8, Perplexity 4.1 (p<0.001); okunabilirlik Gemini 61.16 / ChatGPT-4 58.94 / Claude 51.16 / Perplexity 47.01 |
| TÃ¼rkÃ§e TÄ±bbi LLM (hasta-doktor QA) | 2025 | ACM TALLIP (10.1145/3772000) | Evet | 167,732 gerÃ§ek QA Ã§ifti; Trendyol/Turkcell/SambaLingo ince-ayar (kesin skorlar **belirsiz**) |

**DÃ¼rÃ¼st konumlandÄ±rma:** Model-SEY nedeniyle **"ilk TÃ¼rkÃ§e CXR rapor Ã¼retimi" / algoritmik Ã¶ncelik iddiasÄ± bize KAPALIDIR.** KatkÄ±mÄ±zÄ± yenilik/Ã¶ncelik deÄŸil, Ã¼Ã§ eksen Ã¼zerine kuralÄ±m:
1. **Hasta-yÃ¶nelimli, sadeleÅŸtirilmiÅŸ (lay-language) TÃ¼rkÃ§e deÄŸerlendirme** â€” Model-SEY klinik Ã¼slupta Ã¼retir; GÃ¼neÅŸ (2024) yalnÄ±z metinâ†’metin ve ultrasondur. **GÃ¶rÃ¼ntÃ¼den TÃ¼rkÃ§e hasta-dostu CXR deÄŸerlendirmesi** bir boÅŸluk gibi gÃ¶rÃ¼nmektedir *(bu boÅŸluk iddiasÄ± bugÃ¼nkÃ¼ taramaya dayalÄ±dÄ±r; "ilk/tek" savÄ± YAPILMAMALI)*.
2. **SÄ±nÄ±flandÄ±rma ile rapor Ã¼retimini AYRI Ã¶lÃ§me** â€” danÄ±ÅŸman gereksinimini karÅŸÄ±lar; IHRAS gibi karma pipeline'lardan daha ÅŸeffaftÄ±r. **AMA:** bu iddia, RRG tarafÄ±nda **fiilen bir sonucumuz olduÄŸunda** geÃ§erlidir (bkz. Â§7 kapsam kararÄ±).
3. **En deÄŸerli katkÄ±: etiket sÄ±zÄ±ntÄ±sÄ± teÅŸhisi** â€” BioBERTurk/TurkMedNLI/Model-SEY bunu aÃ§Ä±kÃ§a ele almaz; ancak bu, kendi verimizde gÃ¶sterilmelidir (Â§7).

Ã–nerilen tek cÃ¼mlelik konum: *"DÃ¼ÅŸÃ¼k-kaynaklÄ± TÃ¼rkÃ§e ortamda, hasta-yÃ¶nelimli CXR deÄŸerlendirmesi iÃ§in, standart mimarilerle kurulmuÅŸ, etiket sÄ±zÄ±ntÄ±sÄ±nÄ± kendi verisinde ablasyonla belgeleyen dÃ¼rÃ¼st bir multimodal benchmark."*

---

## 6. Metrik standartlarÄ± (sÄ±nÄ±flandÄ±rma + RRG) â€” uyarÄ±larla

**Rapor Ã¼retimi ekseni** (kullanÄ±mÄ± Â§7 kapsam kararÄ±na baÄŸlÄ±dÄ±r â€” RRG sonucu yoksa bu metrikler henÃ¼z uygulanamaz):

| Metrik | YÄ±l | Venue | Not |
|---|---|---|---|
| SacreBLEU | 2018 | WMT (arXiv:1804.08771) | Tokenizasyon farkÄ± ~**1.8** BLEU tutarsÄ±zlÄ±k yaratÄ±r; sÃ¼rÃ¼m dizesiyle raporla (danÄ±ÅŸmanÄ±n tercihini gerekÃ§elendirir) |
| F1-CheXbert | 2020 | EMNLP | 14 CheXpert gÃ¶zlemi Ã¼zerinden klinik-etkinlik. **Ä°KÄ°NCÄ° DÃ–NGÃœSELLÄ°K UYARISI (hakem H):** etiketimiz MeSH'ten, RRG deÄŸerlendirmemiz CheXbert'ten gelirse + her ikisi de IU'da domain-shift â†’ dikkatli yorumlanmalÄ± bir etkileÅŸim |
| F1-RadGraph / RadGraph | 2022/2021 | EMNLP Findings / NeurIPS | VarlÄ±k+iliÅŸki uyumu; BLEU ile korelasyon zayÄ±f (RÂ²~**0.35â€“0.48**, doÄŸrulanmalÄ±) |
| RadCliQ | 2023 | Patterns | Radyolog hatasÄ±na kalibre kompozit; **dÃ¼ÅŸÃ¼k skor = daha iyi**; Kendall Ï„~0.61 (doÄŸrulanmalÄ±). **FÄ°ZÄ°BÄ°LÄ°TE UYARISI:** aÄŸÄ±r model baÄŸÄ±mlÄ±lÄ±ÄŸÄ± |
| GREEN | 2024 | EMNLP Findings (arXiv:2405.03595) | LLM-tabanlÄ±; Ï„~**0.63â€“0.64** (doÄŸrulanmalÄ±). **FÄ°ZÄ°BÄ°LÄ°TE UYARISI (hakem H): tek 6GB GPU'da pratik DEÄÄ°L â€” API/aÄŸÄ±r model gerekir; donanÄ±m kÄ±sÄ±tÄ±mÄ±zla Ã§eliÅŸir. "Ã–nerilir" derken uygulanabilirlik kaydÄ± zorunlu** |
| RadEval (araÃ§) | 2025 | arXiv:2509.18030 | YukarÄ±dakileri tek pakette hesaplar; tutarlÄ± tablo iÃ§in pratik |

**SÄ±nÄ±flandÄ±rma ekseni (187 normal / 306 anormal, N=493):** Metrics Reloaded (Nature Methods 2024) Ã§erÃ§evesiyle:
- Birincil, eÅŸikten baÄŸÄ±msÄ±z: **AUROC + PR-AUC** (pozitif sÄ±nÄ±f).
- EÅŸiÄŸe baÄŸlÄ±: **F1 + MCC** (dengesizde en gÃ¼venilir tekil Ã¶lÃ§Ã¼t). Accuracy tek baÅŸÄ±na yanÄ±ltÄ±cÄ±.
- **EÅŸik seÃ§imi:** VAL'de (Youden J / F1-maks) seÃ§ilip TEST'te sabit uygulanÄ±r â†’ test sÄ±zÄ±ntÄ±sÄ±nÄ± Ã¶nler. Confusion matrix sabit operasyon noktasÄ±nda + prevalans belirtilerek.
- **Belirsizlik:** TÃ¼m ana skorlar **%95 GA** ile; AUROC iÃ§in **DeLong** (1988) veya bootstrap; image-only 0.779 vs fusion farkÄ± iÃ§in **eÅŸli DeLong testi**.

---

## 7. KANIT PLANI: sÄ±zÄ±ntÄ±yÄ± kendi verimizde gÃ¶sterme (hakem C, J â€” EN KRÄ°TÄ°K, YENÄ°)

Hakem C'nin merkezi eleÅŸtirisi: merkez iddiamÄ±z (0.995 = sÄ±zÄ±ntÄ±) ÅŸu an **tamamen dÄ±ÅŸsal analojiyle** desteklenmektedir; kendi verimizde nedensel kanÄ±t yoktur. **Submission Ã¶ncesi en az bir tamamlanmÄ±ÅŸ yapÄ±cÄ± deney zorunludur** (aksi halde "negatif sonuÃ§ bile eksik kanÄ±tlÄ±" â€” hakem J). Minimum ikna edici set:

1. **MeSH-redaksiyon ablasyonu (EN KRÄ°TÄ°K):** Rapordan MeSH-major terimlerini / patoloji sÃ¶zcÃ¼klerini maskele â†’ text-only AUROC dÃ¼ÅŸÃ¼ÅŸÃ¼nÃ¼ Ã¶lÃ§.
   - Belirgin dÃ¼ÅŸerse â†’ **sÃ¶zcÃ¼ksel (lexical) sÄ±zÄ±ntÄ±** kanÄ±tlanÄ±r.
   - DÃ¼ÅŸmezse (2607.13800'deki gibi ~0.005) â†’ **semantik sÄ±zÄ±ntÄ±** kanÄ±tlanÄ±r.
   - Her iki sonuÃ§ da iddiamÄ±zÄ± asÄ±llar; bu **tek deney merkez iddiayÄ± retorikten kanÄ±ta taÅŸÄ±r.**
2. **FÃ¼zyon-katkÄ± testi (taslakta vardÄ± ama KULLANILMIYORDU â€” Ã¶ne Ã§Ä±kar):** text-only **0.995** = late fusion **0.995** â†’ gÃ¶rÃ¼ntÃ¼, sÄ±zmÄ±ÅŸ metnin Ã¼zerine **sÄ±fÄ±r** katkÄ± yapÄ±yor. Cross-attention'Ä±n 0.993'e *gerilemesi* bile metnin baskÄ±nlÄ±ÄŸÄ±nÄ± gÃ¶sterir. **Bu baÅŸlÄ± baÅŸÄ±na gÃ¼Ã§lÃ¼, ekstra deney gerektirmeyen bir sÄ±zÄ±ntÄ± kanÄ±tÄ±dÄ±r** ve makalenin ana argÃ¼manÄ±nÄ±n bir ayaÄŸÄ± olmalÄ±dÄ±r.
3. **Indication-only fÃ¼zyon (fiilen koÅŸulmalÄ±):** Â§4'teki kurtarma hipotezini IU'da gerÃ§ekten koÅŸtur. Beklenti: 0.99 deÄŸil, image-only 0.779 Ã¼zerine **kÃ¼Ã§Ã¼k ve savunulabilir** (hatta IU'nun boÅŸ/`XXXX` Indication'Ä± nedeniyle **kazanÃ§sÄ±z**) bir sonuÃ§. Negatif Ã§Ä±kmasÄ± bile **dÃ¼rÃ¼st ve yayÄ±nlanabilir** bir bulgudur.

**Not:** Â§3'teki "dÃ¶ngÃ¼sellik teÅŸhisi bizim kendi analizimizdir" ifadesi dÃ¼rÃ¼st â€” ancak analiz = deney (1â€“3) olmalÄ±dÄ±r, retorik deÄŸil.

---

## 8. Split & etiket tÃ¼retme protokolÃ¼ (hakem G, C2 â€” YENÄ°, ZORUNLU)

Bu iki nokta tanÄ±mlanmadan **tÃ¼m sÄ±zÄ±ntÄ± argÃ¼manÄ± havada kalÄ±r:**

1. **Etiket tÃ¼retme kuralÄ± (kesin operasyonel tanÄ±m ÅŸart):** Binary etiket (normal=0 / anormal=1) **tam olarak hangi MeSH major terimlerinden, hangi kuralla** tÃ¼retildi? ("normal"/"no indexing" dÄ±ÅŸÄ±ndaki her major terim anormal mi? Belirsiz/negasyonlu terimler nasÄ±l ele alÄ±ndÄ±?) NegBio/CheXpert-labeler standartlarÄ±yla (Â§2.1) kÄ±yaslanabilir, tekrar-Ã¼retilebilir bir tanÄ±m verilmeli.
2. **Split protokolÃ¼ (hasta dÃ¼zeyi mi?):** Test=493 (187/306) **nereden geliyor?** R2Gen ~590 test'ten farklÄ± â€” bu **kendi split'imiz** demektir ve aÃ§Ä±kÃ§a belgelenmeli. **Kritik risk:** IU'da hasta baÅŸÄ±na birden Ã§ok gÃ¶rÃ¼ntÃ¼/Ã§alÄ±ÅŸma (frontal+lateral) vardÄ±r. BÃ¶lme **hasta dÃ¼zeyinde** yapÄ±lmadÄ±ysa, aynÄ± hastanÄ±n farklÄ± gÃ¶rÃ¼ntÃ¼leri hem train hem test'e dÃ¼ÅŸer â†’ **ayrÄ± bir sÄ±zÄ±ntÄ± kaynaÄŸÄ±** (patient-level leakage). Split'in hasta dÃ¼zeyinde stratifiye olduÄŸu **aÃ§Ä±kÃ§a yazÄ±lmalÄ± ve doÄŸrulanmalÄ±**; deÄŸilse dÃ¼zeltilmelidir.

---

## 9. Venue kararÄ± (FET'26 + bildiri vs SCI-E) â€” hakem I uyarÄ±nca revize

**FET'26 kimliÄŸi:** International Conference of Frontiers of Engineering and Emerging Technologies; ev sahibi **Bahreyn Ãœniversitesi** (FÄ±rat deÄŸil â€” FÄ±rat yazarÄ±n kurumu), 22â€“23 Nisan 2026, son gÃ¶nderim **1 Åubat 2026** (uzatÄ±ldÄ±). **IEEE Xplore + Scopus indeksi konferansÄ±n KENDÄ° iddiasÄ±dÄ±r â€” dahil edilme garanti deÄŸildir.**

**Hakem I â€” Ã§eliÅŸki:** Birincil hedefi indekslemesi yalnÄ±zca "iddia" olan bir konferans yapmak, gerekÃ§enin **son tarih** (kalite deÄŸil) olduÄŸunu gÃ¶sterir. AÅŸaÄŸÄ±daki venue'ler **teyitli** indekslemeye sahiptir:

| Venue | Tarih/yer | Ä°ndeks | Not |
|---|---|---|---|
| **UBMK (11.)** | 16â€“20 Eyl 2026, Ä°stanbul | IEEE Xplore, Scopus, WoS, Ei, DBLP (**teyitli**) | KÃ¶klÃ¼ TÃ¼rk CS konferansÄ±; TÃ¼rkÃ§e eksen uygun |
| **SIU (34.)** | 7â€“10 Tem 2026, Ä°stanbul | IEEE Xplore (**teyitli**) | GÃ¶rÃ¼ntÃ¼ iÅŸleme/AI; image-only kÄ±smÄ± iÃ§in doÄŸal |
| **TIPTEKNO** | 2024â€“26 serisi | IEEE Xplore (**teyitli seri**) | TÄ±bbi gÃ¶rÃ¼ntÃ¼leme/rapor iÃ§in **en isabetli tematik** |
| ASYU | 2026 | IEEE Xplore | Ã‡ift-kÃ¶r 3 hakem; saÄŸlÄ±kta AI Ã¶zel oturumlarÄ± |
| FET'26 | 22â€“23 Nis 2026, Bahreyn | IEEE Xplore/Scopus (**yalnÄ±z iddia**) | YalnÄ±zca son tarih baskÄ±sÄ± veya indeksleme riskini kabul ediyorsak |

**Revize tavsiye (hakem I):** Birincil hedef **teyitli-indeksli bir venue (TIPTEKNO tematik olarak en isabetli; SIU/UBNK takvime gÃ¶re)** olmalÄ±dÄ±r. **FET'26 ancak (a) 1 Åubat son tarihi zorluyorsa ve (b) "indeksleme garanti deÄŸil" riski aÃ§Ä±kÃ§a kabul ediliyorsa** seÃ§ilir; bu tercih metinde gerekÃ§elendirilmelidir. "FÄ±rat ev sahibi" yanlÄ±ÅŸ anlamasÄ±ndan kaÃ§Ä±nÄ±lmalÄ± (Bahreyn ev sahibi).

**SCI-E dergi seÃ§enekleri (geniÅŸletilmiÅŸ versiyon iÃ§in):**

| Dergi | JIF *(2024 JCR, doÄŸrulanmalÄ±)* | Kuartil | APC *(doÄŸrulanmalÄ±)* | Uygunluk |
|---|---|---|---|---|
| **IEEE Access** | 4.2 | Q2 | ~$1,850 | En gerÃ§ekÃ§i SCI-E; uygulamalÄ±/uyarÄ± Ã§alÄ±ÅŸmasÄ± kabul eder. **KABUL ORANI SAYISI KALDIRILDI (hakem I): resmÃ® oran yayÄ±nlanmÄ±yor â€” belirsiz** |
| Diagnostics (MDPI) | ~3.8 | Q1â†”Q2 (belirsiz) | ~2,900 CHF (belirsiz) | TÄ±bbi tanÄ±; dÄ±ÅŸ doÄŸrulama ÅŸansÄ± artÄ±rÄ±r |
| Bioengineering (MDPI) | 3.8â€“4.4 (belirsiz) | Q2 | belirsiz | Biyomedikal AI; Diagnostics alternatifi |
| Applied Sciences (MDPI) | 2.9 | Q2 | ~2,400 CHF | Orta novelty Ã§Ä±tasÄ±; makul yedek |
| BioMedInformatics (MDPI) | â€” (ESCI/Scopus) | â€” | â€” | Konu uyumlu ama dÃ¼ÅŸÃ¼k indeks; yalnÄ±z yedek |

**Ã‡ifte-yayÄ±n / self-plagiarism stratejisi (hakem I â€” taslakta yoktu):** Bildiri â†’ geniÅŸletilmiÅŸ dergi geÃ§iÅŸinde masabaÅŸÄ± reddini Ã¶nlemek iÃ§in **â‰¥%30 yeni/Ã¶rtÃ¼ÅŸmeyen iÃ§erik** gereklidir. Bu farkÄ± saÄŸlayacak somut bileÅŸenler: (i) **dÄ±ÅŸ doÄŸrulama (MIMIC-CXR alt kÃ¼mesi)**; (ii) **en az bir baseline RRG sonucu + modern RRG metrikleri**; (iii) **Â§7 ablasyonlarÄ±nÄ±n tam seti (redaksiyon + indication-only)**. Bildiri versiyonu sÄ±zÄ±ntÄ±-teÅŸhisi Ã§ekirdeÄŸini, dergi versiyonu bu Ã¼Ã§ geniÅŸlemeyi taÅŸÄ±malÄ±; Ã¶rtÃ¼ÅŸen metin yeniden yazÄ±lmalÄ±dÄ±r.

**Net iki aÅŸamalÄ± plan:**
1. **Åimdi bildiri:** Teyitli-indeksli TIPTEKNO/SIU/UBMK (takvime gÃ¶re); FET'26 yalnÄ±z son tarih zorlarsa. Â§7'nin en az 1â€“2 numaralÄ± deneyi tamamlanmÄ±ÅŸ olmalÄ±.
2. **Sonra SCI-E:** Etiket sÄ±zÄ±ntÄ±sÄ± bulgusu + dÃ¼rÃ¼st image-only temel (0.779) + ayrÄ± RRG baseline + dÄ±ÅŸ doÄŸrulama â†’ **IEEE Access** (Ã¶ncelik), sonra **Diagnostics/Bioengineering**.
3. **Hedefleme:** Q1 tÄ±bbi gÃ¶rÃ¼ntÃ¼leme (IEEE TMI, Medical Image Analysis) bu donanÄ±m ve standart yÃ¶ntemlerle **rekabetÃ§i deÄŸildir â€” hedeflemeyin.**

---

## 10. Bizim katkÄ±mÄ±z (net, mÃ¼tevazÄ±, savunulabilir â€” hakem B/D/J uyarÄ±nca revize)

1. **Etiket sÄ±zÄ±ntÄ±sÄ±nÄ±n kendi verimizde gÃ¶sterimi:** IU X-Ray'de MeSH-tÃ¼revli etiketle text-only/fusion ~**0.99** almanÄ±n beklenen bir sÄ±zÄ±ntÄ± artefaktÄ± olduÄŸunu **Â§7'deki redaksiyon ablasyonu + fÃ¼zyon-katkÄ± testiyle kanÄ±tlama**; gerÃ§ek tanÄ± sinyalinin yalnÄ±z image-only **0.779** olduÄŸunu belgeleme. (En yakÄ±n analog JMIR 2025/e77482 bunu aÃ§Ä±k bir tanÄ± olarak ele almamÄ±ÅŸtÄ±r.)
2. **Bilinen protokolÃ¼n yeni kurulumda uygulanmasÄ± (Ä°CAT DEÄÄ°L â€” hakem B):** SÄ±zÄ±ntÄ±-farkÄ±nda deÄŸerlendirme protokolÃ¼nÃ¼n kavramsal Ã§ekirdeÄŸi arXiv:2607.13800'de yayÄ±nlÄ±dÄ±r. **Delta'mÄ±z:** aynÄ± mekanizmanÄ±n **IU X-Ray + MeSH binary etiket + dÃ¼ÅŸÃ¼k-kaynaklÄ± TÃ¼rkÃ§e hasta-yÃ¶nelimli** ortamda ilk kez, kendi verisinde ablasyonla gÃ¶sterilmesi.
3. **KoÅŸullu unimodal-fark tanÄ±sÄ± (hakem D):** text-only âˆ’ image-only AUC farkÄ±nÄ±, **yalnÄ±zca "etiket metinden tÃ¼retildiÄŸinde" nedensel Ã¶nkoÅŸuluyla** bir sÄ±zÄ±ntÄ± gÃ¶stergesi olarak sunma; bunu "yeni metrik" deÄŸil, VQA blind-baseline tanÄ±sÄ±nÄ±n bu gÃ¶reve taÅŸÄ±nmasÄ± olarak konumlama.
4. **FÃ¼zyonu kurtarma Ã¶nerisi â€” yÃ¼ksek risk kabulÃ¼yle (hakem G):** indication-only fÃ¼zyonla mÃ¼tevazÄ± ve *muhtemelen kazanÃ§sÄ±z* bir sonuÃ§; IU'nun boÅŸ/`XXXX` Indication'Ä± ve etiketin tÃ¼m rapordan tÃ¼remesi nedeniyle **yÃ¼ksek baÅŸarÄ±sÄ±zlÄ±k riski taÅŸÄ±yan**, kendi verimizde ampirik olarak sÄ±nanacak bir hipotez.
5. **Modern metrik tamamlamasÄ± (fizibilite kaydÄ±yla):** danÄ±ÅŸmanÄ±n accuracy/F1 + SacreBLEU/METEOR/ROUGE tabanÄ±nÄ± AUROC/PR-AUC/MCC + %95 GA (DeLong) ile gÃ¼Ã§lendirme; RRG metriklerini (F1-CheXbert/RadGraph/RadCliQ/GREEN) **ancak RRG sonucu Ã¼retilirse ve donanÄ±m el veriyorsa** ekleme (GREEN/RadCliQ tek 6GB GPU'da pratik deÄŸil).
6. **TÃ¼rkÃ§e uygulama katmanÄ±:** dÃ¼ÅŸÃ¼k-kaynaklÄ± TÃ¼rkÃ§e iÃ§in hasta-yÃ¶nelimli, ÅŸeffaf, sÄ±zÄ±ntÄ±sÄ± kendi verisinde belgelenmiÅŸ bir multimodal benchmark (yeni model iddiasÄ± deÄŸil).

**BilinÃ§li olarak YAPMADIÄIMIZ iddialar:** "Ä°lk TÃ¼rkÃ§e CXR rapor Ã¼retimi" (Model-SEY kapatÄ±yor); "sÄ±zÄ±ntÄ±-protokolÃ¼nÃ¼ icat ettik" (2607.13800 kapatÄ±yor); "SOTA rapor kalitesi"; "literatÃ¼rde aynÄ± sonuÃ§ var" (yalnÄ±z **aynÄ± mekanizma belgeli** deriz); "birebir Ã¶rtÃ¼ÅŸme" (yalnÄ±z **analog** deriz); mimari yenilik.

**Zorunlu Ã¶n-koÅŸul (hakem J):** DÃ¼rÃ¼stlÃ¼k â‰  boÅŸluk. FET'26 seviyesinde bile ayakta durmak iÃ§in Â§7'nin **redaksiyon ablasyonu + fiilen koÅŸulmuÅŸ indication-only fÃ¼zyonu** ve Â§8'in **etiket kuralÄ± + hasta-dÃ¼zeyi split tanÄ±mÄ±** submission Ã¶ncesi tamamlanmalÄ±dÄ±r.

---

## 11. AtÄ±f verilecek anahtar Ã§alÄ±ÅŸmalar (geniÅŸletilmiÅŸ â€” hakem F)

**SÄ±zÄ±ntÄ±/shortcut Ã§ekirdeÄŸi:**
- Geirhos et al., *Shortcut learning in deep neural networks*, Nature Machine Intelligence, 2020.
- Kapoor & Narayanan, *Leakage and the reproducibility crisis in ML-based science*, Patterns, 2023.
- Shahid & Iqbal, *Prospective Clinical Indication, Post-Hoc Report Leakage, and Fusion Designâ€¦*, arXiv:2607.13800, 2026. **(destekleyici analog â€” hakemsiz preprint, IU DEÄÄ°L)**
- Zech et al., *Variable generalization performanceâ€¦*, PLOS Medicine, 2018.
- DeGrave et al., *AI for radiographic COVID-19 detection selects shortcuts over signal*, Nature Machine Intelligence, 2021.
- Oakden-Rayner et al., *Hidden Stratificationâ€¦*, CHIL, 2020.
- Rafferty & Rajan, *(CXR dataset limitations / evaluation circularity)*, arXiv:2509.15107, 2025.
- *(Ek â€” kÃ¼nye doÄŸrulanmalÄ±)* cross-hospital feature leakage arXiv:2604.00263; "Mask of truth" arXiv:2412.04030.

**Etiket tÃ¼retme + image-only temel (YENÄ° â€” hakem F):**
- Peng et al., *NegBio*, AMIA Summits Transl. Sci., 2018.
- Irvin et al., *CheXpert*, AAAI, 2019; Smit et al., *CheXbert*, EMNLP, 2020.
- Wang et al., *ChestX-ray8*, CVPR, 2017.
- Rajpurkar et al., *CheXNet*, arXiv:1711.05225, 2017.

**GÃ¶rÃ¼ntÃ¼-dil Ã¶n-eÄŸitim (YENÄ° â€” hakem F):**
- Zhang et al., *ConVIRT*, 2020 (â†’ MLHC 2022).
- Huang et al., *GLoRIA*, ICCV, 2021.
- Tiu et al., *CheXzero*, Nature Biomedical Engineering, 2022.

**IU sÄ±nÄ±flandÄ±rma / analog kurulum:**
- *"Explainable AI-Driven Analysis of Radiology Reports Using Text and Image Data"*, JMIR Formative Research (e77482), 2025. **(bizim en yakÄ±n analoÄŸumuz â€” yazar atfÄ± orijinal kÃ¼nyeden doÄŸrulanmalÄ±)**
- Wang et al. (TieNet), CVPR, 2018.

**RRG baseline'larÄ± (R2Gen-split) + LLM-Ã§aÄŸÄ±:**
- Chen et al. (R2Gen), EMNLP, 2020; R2GenCMN, ACL-IJCNLP, 2021.
- XProNet (ECCV 2022), KiUT (CVPR 2023), CvT2DistilGPT2 (Artif. Intell. Med. 2023), R2GenCSR (arXiv 2024, IU-split preprint).
- LLM-Ã§aÄŸÄ± *(kesin metrikler belirsiz)*: MAIRA-2 (arXiv:2406.04449), CheXagent (arXiv:2401.12208), LLaVA-Rad (arXiv:2403.08002), Med-PaLM M (arXiv:2307.14334), RadFM (arXiv:2308.02463).

**MeÅŸru fÃ¼zyon + dÄ±ÅŸ doÄŸrulama:**
- *Indication as Prior Knowledgeâ€¦*, MIMIC-CXR, 2022.
- Johnson et al., *MIMIC-CXR*, Scientific Data, 2019. **(dÄ±ÅŸ doÄŸrulama kÃ¼nyesi â€” YENÄ°, hakem F)**

**TÃ¼rkÃ§e komÅŸu iÅŸ:**
- UÃ§an, Kaya & Kaya, **Model-SEY**, Diagnostics (10.3390/diagnostics15141805), 2025. **(Ã¶ncelik kÄ±sÄ±tÄ±; baÅŸ yazar Dicle Ãœniv., Dicle+FÄ±rat ortak)**

**Metrik standartlarÄ±:**
- Post (SacreBLEU, WMT 2018); RadCliQ (Patterns 2023); GREEN (EMNLP Findings 2024); Metrics Reloaded (Nature Methods 2024); DeLong et al. (1988).

---

## Ek â€” Submission Ã¶ncesi zorunlu aksiyon sÄ±rasÄ± (hakem Ã¶zeti)

1. **Â§7.1 MeSH-redaksiyon ablasyonu** Ã§alÄ±ÅŸtÄ±r â€” sÄ±zÄ±ntÄ± iddiasÄ±nÄ± kendi verinde kanÄ±tla (en kritik).
2. **Â§7.2 fÃ¼zyon-katkÄ± testini** (0.995=0.995 â†’ gÃ¶rÃ¼ntÃ¼ sÄ±fÄ±r katkÄ±) ana argÃ¼mana taÅŸÄ±.
3. **2607.13800'e gÃ¶re delta**yÄ± tek paragrafta netleÅŸtir; "birebir Ã¶rtÃ¼ÅŸme" â†’ "analog".
4. **JMIR/e77482 yazar atfÄ±nÄ±** orijinal kÃ¼nyeden dÃ¼zelt; "hiÃ§ tartÄ±ÅŸmÄ±yor" â†’ "aÃ§Ä±k tanÄ± olarak ele almÄ±yor". **Model-SEY**: Dicle+FÄ±rat ortak, hatalÄ± BLEU-4=0.4395'i Ã§Ä±kar.
5. **Â§8: etiket tÃ¼retme kuralÄ±nÄ± + hasta-dÃ¼zeyi split'i** aÃ§Ä±kÃ§a tanÄ±mla ve doÄŸrula.
6. **RRG kapsam kararÄ±:** ya â‰¥1 baseline RRG sonucu Ã¼ret ya Â§1/Â§6'yÄ± "manzara" olarak kÃ¼Ã§Ã¼lt.
7. **Eksik Ã§ekirdek atÄ±flarÄ±** (NegBio, CheXpert/CheXbert, CheXNet, ConVIRT/GLoRIA/CheXzero, MIMIC-CXR, LLM-Ã§aÄŸÄ± RRG) yerleÅŸtirildi â€” sÃ¼rÃ¼m/metrik doÄŸrulamasÄ± yap.
8. **Venue:** teyitli-indeksli TIPTEKNO/SIU/UBMK'yÄ± birincil deÄŸerlendir; IEEE Access kabul-oranÄ± sayÄ±sÄ± kaldÄ±rÄ±ldÄ±; Ã§ifte-yayÄ±n (â‰¥%30 yeni iÃ§erik) stratejisi eklendi.
9. **"(doÄŸrulanmalÄ±)" etiketlerini** submission Ã¶ncesi teker teker kapat veya ilgili satÄ±rÄ± Ã§Ä±kar.
