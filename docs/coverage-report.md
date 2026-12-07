# eBay tech coverage report

Uporedba onoga što je scraper izvukao sa brojem rezultata koji eBay prikazuje za svaku kategoriju.

## Sažetak
- Ukupno izvučeno: **3,943** unique oglasa
- Kategorija sa poznatim eBay count-om: **30 / 37**
- Zbir eBay count-ova (nije unique, kategorije se preklapaju): **25,282,203**
- Weighted coverage nad poznatim kategorijama: **0.01469%**
- Scraper je radio **3 strane po kategoriji**; coverage je zato nizak po dizajnu, ne zbog parsera.

## Coverage po kategorijama

| Kategorija | Izvučeno | eBay ukupno | Coverage | Strana | Oglasa/strana | Strana za 100% | Sati za 100%* |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sound Cards (Internal) | 124 | 7,990 | 1.5519% | 3 | 41.3 | 193 | 0.4h |
| Virtual Reality | 133 | 58,881 | 0.2259% | 3 | 44.3 | 1,329 | 3.0h |
| Computer Cases & Accessories | 137 | 66,544 | 0.2059% | 3 | 45.7 | 1,456 | 3.2h |
| Smart Watches | 137 | 87,255 | 0.1570% | 3 | 45.7 | 1,909 | 4.2h |
| Tablets & eBook Readers | 140 | 95,361 | 0.1468% | 3 | 46.7 | 2,042 | 4.5h |
| 3D Printers & Supplies | 170 | 128,865 | 0.1319% | 3 | 56.7 | 2,273 | 5.1h |
| Graphics / Video Cards | 118 | 109,421 | 0.1078% | 3 | 39.3 | 2,784 | 6.2h |
| Software | 155 | 154,195 | 0.1005% | 3 | 51.7 | 2,982 | 6.6h |
| CPUs / Processors | 97 | 151,344 | 0.0641% | 3 | 32.3 | 4,686 | 10.4h |
| Desktops & All-In-Ones | 140 | 237,101 | 0.0590% | 3 | 46.7 | 5,077 | 11.3h |
| Monitors, Projectors & Accessories | 109 | 228,160 | 0.0478% | 3 | 36.3 | 6,285 | 14.0h |
| Laptops & Netbooks | 148 | 310,913 | 0.0476% | 3 | 49.3 | 6,307 | 14.0h |
| Cell Phone & Smartphone Parts | 174 | 473,564 | 0.0367% | 3 | 58.0 | 8,165 | 18.1h |
| Keyboards, Mice & Pointers | 129 | 392,108 | 0.0329% | 3 | 43.0 | 9,119 | 20.3h |
| Surveillance & Smart Home Electronics | 131 | 400,702 | 0.0327% | 3 | 43.7 | 9,169 | 20.4h |
| Home Networking & Connectivity | 92 | 309,260 | 0.0297% | 3 | 30.7 | 10,074 | 22.4h |
| Fans, Heat Sinks & Cooling | 126 | 445,819 | 0.0283% | 3 | 42.0 | 10,615 | 23.6h |
| Computer Cables & Connectors | 153 | 874,801 | 0.0175% | 3 | 51.0 | 17,153 | 38.1h |
| Drives, Storage & Blank Media | 124 | 712,834 | 0.0174% | 3 | 41.3 | 17,260 | 38.4h |
| Cell Phones & Smartphones | 69 | 409,309 | 0.0169% | 3 | 23.0 | 17,796 | 39.5h |
| Unlocked Cell Phones & Smartphones | 35 | 220,097 | 0.0159% | 3 | 11.7 | 18,812 | 41.8h |
| Portable Audio & Headphones | 124 | 876,673 | 0.0141% | 3 | 41.3 | 21,227 | 47.2h |
| Enterprise Networking, Servers | 101 | 1,030,525 | 0.0098% | 3 | 33.7 | 30,579 | 68.0h |
| Laptop & Desktop Accessories | 145 | 1,516,305 | 0.0096% | 3 | 48.3 | 31,393 | 69.8h |
| Electronics (all) | 138 | 1,496,641 | 0.0092% | 3 | 46.0 | 32,536 | 72.3h |
| Memory (RAM) | 117 | 1,432,869 | 0.0082% | 3 | 39.0 | 36,740 | 81.6h |
| Printers, Scanners & Supplies | 110 | 1,662,244 | 0.0066% | 3 | 36.7 | 45,293 | 100.7h |
| Motherboards | 109 | 1,712,554 | 0.0064% | 3 | 36.3 | 47,178 | 104.8h |
| Cell Phone Accessories | 158 | 2,689,963 | 0.0059% | 3 | 52.7 | 51,043 | 113.4h |
| Computer Components & Parts | 71 | 6,989,905 | 0.0010% | 3 | 23.7 | 294,933 | 655.4h |
| Computers, Tablets & Network Hardware | 4 | n/a | n/a | 1 | 4.0 | n/a | n/a |
| Cell Phones, Smart Watches & Accessories | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| Video Games & Consoles | 8 | n/a | n/a | 1 | 8.0 | n/a | n/a |
| Cameras & Photo | 8 | n/a | n/a | 1 | 8.0 | n/a | n/a |
| TV, Video & Home Audio | 8 | n/a | n/a | 1 | 8.0 | n/a | n/a |
| Vehicle Electronics & GPS | 129 | n/a | n/a | 3 | 43.0 | n/a | n/a |
| eBay Refurbished | 72 | n/a | n/a | 2 | 36.0 | n/a | n/a |

*Gruba procena: 8 sekundi po strani (5s delay + ~3s učitavanje), bez blokada.

## Kvalitet scrapera po stranici

| Kategorija | Pokušano | Uspešno | Success rate | Prosečno kartica/strana | Fail events | Recovery |
|---|---:|---:|---:|---:|---:|---:|
| phone-accessories | 3 | 3 | 100.0% | 65.0 | 1 | 1 |
| desktops | 3 | 3 | 100.0% | 64.0 | 0 | 0 |
| cables | 3 | 3 | 100.0% | 63.0 | 0 | 0 |
| 3d-printers | 3 | 3 | 100.0% | 61.7 | 0 | 0 |
| phone-parts | 3 | 3 | 100.0% | 60.0 | 2 | 2 |
| laptops | 3 | 3 | 100.0% | 59.7 | 1 | 1 |
| laptop-accessories | 3 | 3 | 100.0% | 58.3 | 0 | 0 |
| tablets | 3 | 3 | 100.0% | 56.0 | 1 | 1 |
| smartwatches | 3 | 3 | 100.0% | 55.3 | 0 | 0 |
| electronics-all | 2 | 1 | 50.0% | 55.0 | 2 | 1 |
| keyboards-mice | 3 | 3 | 100.0% | 54.3 | 0 | 0 |
| smart-home | 3 | 3 | 100.0% | 54.0 | 1 | 1 |
| portable-audio | 3 | 3 | 100.0% | 53.3 | 0 | 0 |
| software | 3 | 3 | 100.0% | 52.7 | 0 | 0 |
| vr | 3 | 3 | 100.0% | 51.7 | 0 | 0 |
| enterprise-networking | 3 | 3 | 100.0% | 51.7 | 0 | 0 |
| gpus | 3 | 3 | 100.0% | 50.7 | 0 | 0 |
| cases | 3 | 3 | 100.0% | 49.3 | 0 | 0 |
| ram | 3 | 3 | 100.0% | 48.7 | 1 | 1 |
| components | 3 | 3 | 100.0% | 48.7 | 1 | 1 |
| storage | 3 | 3 | 100.0% | 48.0 | 1 | 1 |
| cooling | 3 | 3 | 100.0% | 47.7 | 0 | 0 |
| vehicle-electronics | 3 | 3 | 100.0% | 46.3 | 1 | 1 |
| printers | 3 | 3 | 100.0% | 45.7 | 1 | 1 |
| sound-cards | 3 | 3 | 100.0% | 45.3 | 2 | 2 |
| monitors | 3 | 3 | 100.0% | 44.7 | 1 | 1 |
| motherboards | 3 | 3 | 100.0% | 42.3 | 0 | 0 |
| home-networking | 3 | 3 | 100.0% | 42.3 | 0 | 0 |
| refurbished | 3 | 2 | 66.7% | 36.5 | 2 | 1 |
| cpus | 3 | 3 | 100.0% | 36.0 | 0 | 0 |
| smartphones | 3 | 3 | 100.0% | 31.3 | 1 | 1 |
| unlocked-phones | 3 | 3 | 100.0% | 31.3 | 0 | 0 |
| video-games | 3 | 3 | 100.0% | 8.0 | 0 | 0 |
| cameras | 3 | 3 | 100.0% | 8.0 | 0 | 0 |
| tv-audio | 3 | 3 | 100.0% | 8.0 | 0 | 0 |
| computers-all | 3 | 3 | 100.0% | 8.0 | 0 | 0 |
| phones-all | 3 | 3 | 100.0% | 8.0 | 0 | 0 |

## Zaključak
- Standardne kategorije vraćaju **~40–65 kartica po strani** i imaju **100% uspešnih strana**.
- Najniži coverage je posledica ogromnog eBay inventory-ja i ograničenja na 3 strane, ne loše ekstrakcije.
- `video-games`, `cameras`, `tv-audio`, `computers-all`, `phones-all` vraćaju landing layout sa samo 8 kartica.
- Potpuni crawl je praktičan samo za manje kategorije (npr. sound-cards ~193 strane); za laptops ~6.300 strana i za components ~295.000 strana.
- eBay count varira po lokaciji/proxy izlazu; brojevi su aproksimativni.
