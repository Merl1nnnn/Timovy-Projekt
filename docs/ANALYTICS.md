# Analytics section / Розділ «Аналітика»

Short reference for the analytics part of the dashboard. Status: first version on branch `feature/analytics-redesign`.
Короткий опис аналітичної частини дашборду. Статус: перша версія в гілці `feature/analytics-redesign`.

## 1. Structure / Структура

| Item | English | Українською |
|---|---|---|
| Entry point | Sidebar item **Analytics** opens the market overview; its sub-items appear underneath. | Пункт **Аналітика** в бічному меню відкриває огляд ринку, а під ним з'являються підпункти. |
| Shared filter | One filter at the top of every analytics page: specialisation, seniority, city, work form, company size. It applies to all tabs and shows the sample size (n). | Один фільтр угорі кожної сторінки аналітики: спеціалізація, рівень, місто, форма роботи, розмір компанії. Діє на всіх вкладках і показує розмір вибірки (n). |
| Sticky tab bar | Tabs stay at the top while scrolling. Once the filter has scrolled away, the bar also shows a one-line filter summary and a "Change filter" button. | Смуга вкладок залишається вгорі під час прокрутки. Коли фільтр прокрутили, смуга показує ще й короткий підсумок фільтра та кнопку «Змінити фільтр». |
| Small-sample warning | Shown when fewer than 30 postings match. | Показується, якщо підходить менше 30 вакансій. |
| Separate from postings | The sidebar filters belong to the Postings page only. | Фільтри бічної панелі стосуються лише сторінки «Вакансії». |
| Routes | `#/analytics`, `#/analytics/skills`, `/trends`, `/links`, `/pay`, `/market`, `/esco`, `/forecast` | `#/analytics`, `#/analytics/skills`, `/trends`, `/links`, `/pay`, `/market`, `/esco`, `/forecast` |

## 2. Tabs / Вкладки

| Tab / Вкладка | Question / Питання | Content / Вміст | Status / Статус |
|---|---|---|---|
| **Market overview / Огляд ринку** | What is happening on the market? / Що відбувається на ринку? | Four key figures (postings, unique skills, median pay, remote share), key findings in words, top-10 skills, distribution by specialisation / seniority / city, jump cards to other tabs, data quality note. / Чотири ключові цифри (вакансії, унікальні навички, медіана зарплати, частка remote), висновки словами, топ-10 навичок, розподіл за спеціалізацією / рівнем / містом, картки переходу на інші вкладки, примітка про якість даних. | Done / Готово |
| **Skills / Навички** | Which skills are requested? / Які навички потрібні? | Ranking of the top 15 skills, required or nice-to-have. / Рейтинг топ-15 навичок, обов'язкових або бажаних. | Done (basic) / Готово (базово) |
| **Trends / Тренди** | What grows and what falls? / Що росте і що падає? | Active, added and updated postings over time (7 / 30 / 90 days), with a note on how many days the history covers. / Активні, додані й оновлені вакансії в часі (7 / 30 / 90 днів) з приміткою, скільки днів охоплює історія. | Partly: per-skill share over time needs `posted_at` and scheduled collection. / Частково: частка навички в часі потребує `posted_at` і збору за розкладом. |
| **Skill links / Зв'язки навичок** | What is requested together? / Що потрібне разом? | Co-occurrence matrix or graph, "if A, B, C then probably D". / Матриця або граф co-occurrence, «якщо A, B, C, то ймовірно й D». | Placeholder / Заглушка |
| **Pay / Зарплати** | How much is paid? / Скільки платять? | Median advertised minimum by specialisation, seniority or city; comparison by company size. EUR per month only. / Медіана оголошеного мінімуму за спеціалізацією, рівнем або містом; порівняння за розміром компанії. Лише EUR на місяць. | Done (basic) / Готово (базово) |
| **Market / Ринок** | Where and who hires? / Де і хто наймає? | Cities, top employers, company size, remote vs on site. / Міста, топ роботодавців, розмір компанії, віддалено чи в офісі. | Done (basic) / Готово (базово) |
| **ESCO** | How does it map to the official model? / Як це лягає на офіційну модель? | Coverage of ESCO occupations and skills, unmapped skills. / Покриття професій і навичок ESCO, незіставлені навички. | Placeholder (mapping not implemented) / Заглушка (мапінг не реалізовано) |
| **Forecast / Прогноз** | What happens next? / Що буде далі? | Demand outlook. / Прогноз попиту. | Placeholder (needs weeks of history) / Заглушка (потрібна історія за тижні) |

## 3. Data used / Використані дані

| Field / Поле | Used for / Для чого | Note / Примітка |
|---|---|---|
| `required_skills`, `nice_to_have_skills` | Skills ranking, findings / Рейтинг навичок, висновки | Normalised skill names / Нормалізовані назви |
| `specialization`, `seniority`, `location` | Filter, distributions / Фільтр, розподіли | Six specialisations only; some values are empty / Лише шість спеціалізацій; є порожні значення |
| `salary_min`, `salary_currency`, `salary_period` | Pay tab, overview / Вкладка зарплат, огляд | Median of the advertised minimum; EUR per month only / Медіана оголошеного мінімуму; лише EUR на місяць |
| `remote` | Work form filter / Фільтр форми роботи | Yes/no only; hybrid is not distinguished / Лише так/ні; гібрид не розрізняється |
| `company`, `company_size` | Market tab, filter / Вкладка «Ринок», фільтр | Company size is unknown for most real postings / Розмір компанії невідомий для більшості реальних вакансій |
| `low_confidence` | Data quality note / Примітка про якість | Heuristic flag, not a probability / Евристична позначка, а не ймовірність |
| History snapshots (browser) | Trends tab / Вкладка «Тренди» | Stored in `localStorage`, not on a server / Зберігається в `localStorage`, не на сервері |

## 4. Known limitations / Відомі обмеження

| English | Українською |
|---|---|
| Postings have no publication date (`posted_at`), only a parsing date, so real time series are not possible yet. | У вакансій немає дати публікації (`posted_at`), лише дата парсингу, тому справжні часові ряди поки неможливі. |
| History accumulates in the visitor's browser, so it differs between visitors. | Історія накопичується в браузері відвідувача, тому відрізняється в різних людей. |
| Pay comparison by company size is often empty on real data. | Порівняння зарплат за розміром компанії на реальних даних часто порожнє. |
| Czech and German show English text for the new analytics labels; Slovak, English and Ukrainian are complete. | Чеська й німецька показують англійський текст для нових підписів аналітики; словацька, англійська й українська повні. |
| This section is for analysts. A separate tab for job seekers (skill profile and match percentage, stored only in the browser) is planned. | Цей розділ для аналітиків. Окрема вкладка для тих, хто шукає роботу (профіль навичок і відсоток збігу, лише в браузері), запланована. |

## 5. Files / Файли

| File | Role / Роль |
|---|---|
| `frontend/analytics.js` | Filter logic, tab rendering, sub-menu and sticky bar behaviour / Логіка фільтра, відображення вкладок, підменю і липка смуга |
| `frontend/index.html` | Analytics markup: filter, tab bar, one block per tab / Розмітка аналітики: фільтр, смуга вкладок, блок на кожну вкладку |
| `frontend/style.css` | Styles at the end of the file ("Analytics" section) / Стилі в кінці файлу (розділ «Analytics») |
| `frontend/app.js` | Routing (`#/analytics/<tab>`), shared charts (`chart`, `bars`, `rank`) / Маршрутизація і спільні графіки |

To add a new tab: add its id to `ANALYTICS_TABS`, a `sub-<id>` block in `index.html`, a link in the sidebar and tab bar, a render function in `analytics.js`, and the label strings.
Щоб додати нову вкладку: додайте її id в `ANALYTICS_TABS`, блок `sub-<id>` в `index.html`, посилання в меню та смузі вкладок, функцію відображення в `analytics.js` і підписи.
