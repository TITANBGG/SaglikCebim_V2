# Prediction vs Rapor (örnek test vakaları)

> Test n=493. Image eşik=0.4, Text eşik=0.25. 0=normal, 1=anormal.

| Görüntü | Gerçek | Image olasılık→tahmin | Text olasılık→tahmin | Rapor (kısaltılmış) |
|---|:--:|:--:|:--:|---|
| CXR3252_IM-1542-1001.png | 0 | 1.0→1 | 0.001→0 | No evidence of airspace opacity. No effusion or noncalcified nodules. No evidence of pneumothorax. Normal hear… |
| CXR947_IM-2442-1001.png | 0 | 0.998→1 | 0.405→1 | The cardiomediastinal silhouette is normal in size and contour. No focal consolidation, pneumothorax or large … |
| CXR1116_IM-0079-1001.png | 1 | 0.006→0 | 0.968→1 | Cardiac size, mediastinal contour, and pulmonary vascularity are within normal limits. No focal consolidation,… |
| CXR106_IM-0042-1001.png | 0 | 0.991→1 | 0.001→0 | Heart size and mediastinal contour are normal. Pulmonary vascularity is normal. Lungs are clear. No pleural ef… |
| CXR1604_IM-0392-1001.png | 1 | 0.011→0 | 0.977→1 | Heart size, mediastinal silhouette and pulmonary vascularity are within normal limits. No focal consolidation,… |
| CXR3910_IM-1987-1001.png | 1 | 0.013→0 | 0.997→1 | Heart size and cardiomediastinal contours are normal. Low lung volumes without focal airspace opacity, pleural… |
| CXR1864_IM-0558-1001.png | 1 | 0.015→0 | 0.998→1 | Heart size borderline enlarged. No focal alveolar consolidation, no definite pleural effusion seen. No typical… |
| CXR765_IM-2311-2001.png | 0 | 0.984→1 | 0.003→0 | The heart size and pulmonary vascularity appear within normal limits. The lungs are free of focal airspace dis… |
| CXR1441_IM-0285-1001.png | 1 | 0.996→1 | 0.999→1 | The heart is normal in size. The mediastinum is within normal limits. There is retrocardiac density which XXXX… |
| CXR2174_IM-0787-1001.png | 0 | 0.012→0 | 0.003→0 | The XXXX examination consists of frontal and lateral radiographs of the chest. The cardiomediastinal contours,… |
| CXR2400_IM-0950-1001.png | 1 | 0.955→1 | 0.996→1 | Stable cardiomegaly with large hiatal hernia. The lungs are clear… |
| CXR2908_IM-1312-1001.png | 1 | 0.926→1 | 0.998→1 | Heart size is upper limits of normal but stable. Mediastinal contours are within normal limits.. Chronically i… |

**Yorum:** Image-only'nin yanıldığı (ör. görüntüde belirsiz) vakalarda text, raporun sonucunu okuyarak neredeyse her zaman doğru — bu, text kanalının tanı koymadığını, etiketin kaynağı olan raporu okuduğunu gösterir (sızıntı).