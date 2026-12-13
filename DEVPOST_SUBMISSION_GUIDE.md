# Cloud9 × JetBrains "Sky's The Limit" Hackathon — Başvuru & Kazanma Rehberi (v2.0)

**Hedef Kategori:** Category 2 — *League of Legends (Macro Scouting, Draft Management & Automated Scouting Reports)*  
**Son Başvuru:** **12 Ocak 2027, saat 11:00 PT (TSİ 22:00)**  
**Ödül:** 1. **$6.000 + GDC (uçak/otel/bilet) + 1 yıl JetBrains All Products Pack** | 2. **$2.000**

---

## Neden v2.0 Kazandırır? (5 Jüri Kriterine Tam Uyum)

1. **Technological Implementation & JetBrains Zorunluluğu:**
   - `.idea/runConfigurations/` + `.idea/fearlessedge.iml` + [backend/fearlessedge.http](backend/fearlessedge.http) (**JetBrains HTTP Client** test koleksiyonu) hazır.
   - Hem **GRID Central Data GraphQL**, hem **GRID Series State GraphQL**, hem **GRID File Download JSONL** hem de offline `.jsonl` desteği var.
   - **Sıfır AI kredisi**: Tüm analizler Bayesian konfor skoru, marjinal konfor paylaşımı, kompozisyon denge matrisi ve tarihsel duo sinerji madenciliğiyle deterministik çalışır.
2. **Design (Tam Ürün Deneyimi):**
   - Gerçek **20 adımlı LoL rekabetçi draft sahnesi** (`B1-B3 | P1-P3 | B4-B5 | P4-P5`), **30 saniyelik sahne saati**, Riot Data Dragon şampiyon portreleri ve canlı AD/AP/Engage/Frontline kompozisyon barları.
3. **Potential Impact & Quality of Idea:**
   - **Automated Scouting Dossier** sekmesi (`G1→G5 Pool Collapse Matrix`, taraf seçimi önerisi `BLUE vs RED`, tek tık PDF yazdırma ve `.md` indirme) doğrudan kategori açıklamasında istenen *"automated scouting report generation"* gereksinimini karşılar.
   - `DAMAGE SKEW` (kalan orta koridor havuzu %100 AD kaldı uyarısı) ve `BLIND-PICK TRAP` (kör seçim şampiyonu tükendi uyarısı) gerçek koç içgörüleri sunar.

---

## Gönderim Öncesi Senin Yapacağın 4 Kısa Adım (Kredi Harcamadan)
1. **PyCharm / WebStorm'da Aç & Çalıştır:**
   - `C:\Users\GUVEN POLAT\.gemini\antigravity\scratch\fearlessedge` klasörünü PyCharm (veya WebStorm) ile aç, `FearlessEdge Backend (FastAPI)` konfigürasyonunu çalıştır ve `backend/fearlessedge.http` içindeki bir isteği IDE içinden tetikle (kural gereği JetBrains IDE kullanımını videoda 10 saniye göstermek puan kazandırır).
2. **GitHub'a Public Push:**
   - Kendi GitHub hesabında `fearlessedge` adında **public** repo aç ve bu klasörü push'la (`LICENSE` MIT hazır).
3. **Ücretsiz GRID Hackathon Key (İsteğe Bağlı ama Güzel Artı):**
   - Devpost sayfasındaki GRID erişim linkinden ücretsiz key alıp `GRID API & JSONL` sekmesinde bir canlı seri çekerek videoda gösterebilirsin (key almasan bile yerleşik 8 JSONL dosyasıyla tüm sistem eksiksiz çalışır).
4. **3 Dakikalık Demo Video Çekimi (Konuşmasız / Ekran Kaydı + Kısa İngilizce Başlıklarla):**
   - `0:00–0:25`: PyCharm + `fearlessedge.http` + sıfır AI kredisi mimarisi.
   - `0:25–1:25`: **Live Draft War Room** — C9 vs TL Bo5 Game 3 seç, 30s sahne saatini başlat, `Execute Ban` / `Lock Pick` ile 20 adımlı draftı ilerlet, `CRITICAL PINCH` ve `AD/AP` kompozisyon uyarılarını göster.
   - `1:25–2:10`: **Scouting Dossier & G1–G5** — G1'den G5'e havuz çöküş tablosunu, `BLUE/RED` taraf önerisini ve `.md` / PDF çıktısını göster.
   - `2:10–2:45`: **Macro Fingerprint (0–15m)** — Voidgrub vs Dragon barını ve interaktif Sihirdar Vadisi haritası katmanlarını göster.
   - `2:45–3:00`: **GRID API & JSONL Hub** — Ham JSONL önizleme + dosya yükleme / GRID GraphQL bağlantısını göster.
