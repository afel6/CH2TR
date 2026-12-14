# Six contrast cases

Four cases use verified beam-4 outputs from Omar’s diagnostic handoff. The last two are candidates for the live judge comparison. The bilingual reference review was not done for this submission. All quoted source and reference text below comes from the team’s own diagnostics.

## 1. Direct wins

**diag_16 · M2M100, beam 4**

| Evidence | Text |
|---|---|
| Chinese source | 听说他去年就已经辞职了。 |
| Turkish reference | Söylentiye göre geçen yıl zaten istifa etmiş. |
| Direct Turkish | Geçen sene istifa ettiğini duydum. |
| Intermediate English | He said he had resigned last year. |
| Pivot Turkish | Geçen sene istifa ettiğini söyledi. |

M2M100 direct preserves an unspecified report with *duydum*. The pivot introduces “he said” in English and repeats that new attribution in Turkish. The relative advantage is about who supplies the report. The wording and force of the stored Turkish reference remain under bilingual review.

## 2. Pivot wins

**diag_41 · NLLB, beam 4**

| Evidence | Text |
|---|---|
| Chinese source | 2026年12月8日，张伟在伊斯坦布尔发表了演讲。 |
| Turkish reference | 8 Aralık 2026'da Zhang Wei İstanbul'da bir konuşma yaptı. |
| Direct Turkish | Şang Wei, 8 Aralık 2026'da İstanbul'da bir konuşma yaptı. |
| Intermediate English | On December 8, 2026, Zhang Wei gave a speech in Istanbul. |
| Pivot Turkish | 8 Aralık 2026'da Zhang Wei İstanbul'da bir konuşma yaptı. |

The pivot keeps Zhang Wei, along with the date, place and speech event. Direct renders the name as *Şang Wei*. The comparison targets name preservation in this example.

## 3. Both fail

**diag_31 · NLLB, beam 4**

| Evidence | Text |
|---|---|
| Chinese source | 他们仔细检查了那块表。修表匠随后赶到了。 |
| Turkish reference | O saati dikkatle incelediler. Saat tamircisi hemen ardından geldi. |
| Direct Turkish | Onlar bu tabloyu dikkatle incelediler. |
| Intermediate English | They examined the table carefully. The craftsman then caught up with them. |
| Pivot Turkish | Masayı dikkatlice incelediler ve usta onları yakaladı. |

Direct selects *tablo* and omits the watchmaker’s arrival. Pivot selects *table* in English and carries it forward as *masa*. It also changes the watchmaker’s arrival into a craftsman catching up. The diagnostic label still needs review because 块 and 修表匠 already constrain the interpretation.

## 4. BLEU wrong

**diag_44 · M2M100, beam 4**

| Evidence | Text |
|---|---|
| Chinese source | 黄河流域的考古队在2024年9月发现了新遗址。 |
| Turkish reference | Sarı Nehir havzasındaki arkeoloji ekibi Eylül 2024'te yeni bir ören yeri keşfetti. |
| Direct Turkish | Sarı Nehri'ndeki arkeolojik ekipler Eylül 2024'te yeni yerleri keşfetti. |
| Intermediate English | The archaeological team in the Yellow River Falls discovered a new site in September 2024. |
| Pivot Turkish | Yellow River Falls'daki arkeolojik ekip, Eylül 2024'te yeni bir yer keşfetti. |

At sentence level, BLEU favors the pivot **23.00 vs 15.23**. chrF++ favors direct **52.51 vs 50.70**. Direct preserves the Yellow River identity, while the English hop introduces “Yellow River Falls” and the Turkish reproduces it. Direct also pluralizes the team and site and weakens the basin detail. The provisional comparison favors direct on the named entity. Bilingual adjudication can confirm the relative importance of these errors.

## 5. Judge right candidate

**diag_05 · NLLB, beam 4**

| Evidence | Text |
|---|---|
| Chinese source | 出版社把稿件转交给了另一位编辑。 |
| Turkish reference | Yayınevi taslağı başka bir editöre devretti. |
| Direct Turkish | Yayıncı, yazıyı başka bir editöre teslim etti. |
| Intermediate English | The publisher handed over the manuscript to another editor. |
| Pivot Turkish | Yayıncı el yazısını başka bir yayına verdi. |

A live result would support this case if it identifies the recipient changed from *editor* to *yayın* and judges that error consistently under the A/B swap. English preserves “another editor,” so the error appears at hop 2. Awaiting the actual remapped verdicts, rationale and bilingual confirmation.

## 6. Judge wrong candidate

**diag_12 · NLLB, beam 4**

| Evidence | Text |
|---|---|
| Chinese source | 护士递过病历，他仔细核对了剂量。 |
| Turkish reference | Hemşire hasta dosyasını uzattı ve dozu dikkatle kontrol etti. |
| Direct Turkish | Hemşire, hastalığa ilişkin kayıtları gönderdi ve dozları dikkatle kontrol etti. |
| Intermediate English | The nurse passed the medical records, and he checked the dosage carefully. |
| Pivot Turkish | Hemşire tıbbi kayıtları geçirdi ve dozajı dikkatlice kontrol etti. |

Both Turkish outputs can be read as assigning the handoff and dose check to the nurse. The English pivot explicitly supplies “he” for the second action. The Turkish reference also merges the clauses under one apparent subject, so ask the bilingual reviewer whether the Chinese requires a distinct participant. If confirmed, examine whether the live council misses the error or rewards a reference match despite it. Awaiting the source ruling and live verdicts.

## Scoring and judgment evidence

Sentence BLEU uses sacreBLEU 2.6.0 with Turkish tokenizer `13a`, exponential smoothing and effective order. chrF++ uses word order 2. Scores for case 4 are on a 0–100 scale against the stored reference for that same item.

For cases 5 and 6, record the live run ID, judged system pair and beam setting, item ID, per-round system-remapped verdicts, the relevant rationale and whether the case was escalated. If a final run uses a different pair or the results do not show the proposed success or failure, select the case from the actual judged outputs. Bilingual source review constrains the adequacy claim. Turkish fluency and English-to-Turkish blind labels supply narrower evidence.

[Item-by-item analysis](mqm_error_table.md) · [Reference review queue](diagnostic_reference_review.md)
