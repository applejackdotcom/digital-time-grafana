# Karar günlüğü

## 2026-12-06

- **MVP yerel-only PostgreSQL + Grafana.** Kaynak ve dashboard gizliliği için seçildi; Docker gerekir.
- **Önce sentetik demo.** İlk ekran gerçek kullanıcı verisi içermeden kullanılabilir.
- **Custom panel zorunlu ödev çıktısı.** Plugin `digital-time-panel`; UI’da “Developed by Student” gösterir (Git identity ilk adı Student; panel seçeneğinden değiştirilebilir).
- **UTC sakla / Europe-Istanbul göster.** Gün aralıkları timezone-aware half-open UTC aralığına çevrilir; DST dönüşümü test edilir.
- **GitHub Events API ilk connector.** Event zamanı kullanılır; push timestamp commit author tarihi diye adlandırılmaz. 30 günlük/300 event sınırı coverage olarak belirtilir.
- **Eksik veriyi sıfırdan ayır.** SQL zero değerini yalnızca source coverage aralığı içinde üretir; coverage yoksa `NULL`.
- **ICS yalnızca ders label’ı ve aralıkları.** Konum/açıklama alanları normalize edilmiş kayıtta yok.
- **AI prompt/yanıt yok.** OpenRouter metrikleri runtime metadata discovery ile seçilir; Cline/Codex/Manus/Gemini/Antigravity formatı doğrulanana kadar CSV fallback.
- **Screen-time export belirsiz.** CSV importer hazır; macOS export ve Android helper sonraki fazda.
- **Hava Open-Meteo.** Historical reanalysis ve forecast ayrı status key ile saklanır; koordinatlar kullanıcı konfigürasyonuna bağlı.
- **MVP başlangıcında günlük scheduler yüklenmedi.** İlk planda script sağlanıp cihaz kurulumu sonraya bırakılmıştı; 2026-12-09 kararını aşağıda güncelledik.

## 2026-12-09

- **Günlük yenileme macOS LaunchAgent ile zamanlanır.** Kullanıcının isteğiyle `make install-daily-refresh` her gün saat 07:00 yerel saate kurar; `make uninstall-daily-refresh` geri alır. Script yalnız kaynak verilerini upsert eder; Mac güç durumu logunu ham dosyaya yazmaz.

## Açık varsayımlar

- Grafana ve Postgres Docker image’ları internet erişimi olan ilk kurulumda çekilecek.
- Grafana/Postgres container, secret değerlerini host `.env` dosyasından alacak.
- `Student` plugin görünüm adı istenen yazım değilse panel seçeneğiyle değiştirilecek.
