# 6. Сценарии выполнения

Статус: `draft`.

Состояние задания, состояние загрузки, текущий этап, глоссарий, модель и состояние экспорта учитываются отдельными автоматами. Набор автоматов и канонические имена состояний согласованы с материалом `state.md`; события и условия переходов — предложение на ревью. Состояния диаграмм **не равны** состояниям `State` в LangGraph: здесь фиксируется семантика предметной области, маппинг на `State` workflow выполняется при реализации.

## Канонические имена состояний

Коллизии имён из исходного материала разрешены длинными именами без префиксов (`document_accepted`, `glossary_accepted`, `llm_failed` и т.д.). Полный перечень:

| Автомат | Состояние | Описание |
|---|---|---|
| Task | `configuring` | Настройка задания |
| Task | `language_validation` | Проверка языковой пары |
| Task | `language_conflict` | Языки совпадают (конфликт) |
| Task | `running` | Выполнение перевода (конвейер этапов) |
| Task | `awaiting_user` | Логическое суперсостояние ожиданий |
| Task | `awaiting_glossary_decision` | Ожидание решения по глоссарию |
| Task | `awaiting_warning_decision` | Ожидание решения по предупреждению |
| Task | `failed` | Ошибка выполнения |
| Task | `retrying` | Повторное выполнение |
| Task | `cancel_requested` | Отмена запрошена (не подтверждена) |
| Task | `cancelled` | Обработка отменена (терминальное) |
| Task | `decision_timed_out` | Истекло время ожидания решения (терминальное) |
| Task | `completed` | Обработка завершена (терминальное) |
| Upload | `no_file` | Файл не выбран |
| Upload | `uploading` | Загрузка файла |
| Upload | `uploaded` | Файл загружен |
| Upload | `upload_failed` | Ошибка загрузки |
| Upload | `document_accepted` | Документ принят |
| Upload | `document_rejected` | Документ отклонён |
| Stages | `assessing_document` | Проверка пригодности документа |
| Stages | `extracting_document` | Извлечение содержимого |
| Stages | `recognizing_text` | Распознавание текста (OCR) |
| Stages | `checking_document` | Проверка содержимого |
| Stages | `cleaning_document` | Очистка представления |
| Stages | `classifying_topic` | Определение тематики |
| Stages | `building_glossary` | Формирование глоссария |
| Stages | `segmenting` | Разбиение текста на сегменты |
| Stages | `translating` | Перевод сегментов |
| Stages | `postprocessing` | Постобработка и сборка результата |
| Stages | `blocked_ocr_required` | Заблокировано: требуется OCR |
| Stages | `blocked_content_loss` | Заблокировано: потеря содержимого |
| Glossary | `editing_dirty` | Правки есть, не сохранены (запуск заблокирован) |
| Glossary | `saving_glossary` | Сохранение глоссария |
| Glossary | `editing_saved` | Изменения сохранены |
| Glossary | `approving_glossary` | Принятие глоссария |
| Glossary | `glossary_accepted` | Глоссарий принят |
| Glossary | `approval_failed` | Ошибка принятия |
| Glossary | `version_saved` | Версия глоссария сохранена |
| Glossary | `version_approved` | Версия глоссария утверждена |
| Model | `loading` | Загрузка модели в runtime |
| Model | `model_ready` | Модель готова |
| Model | `model_in_use` | Модель обслуживает запрос |
| Model | `unloading` | Выгрузка модели |
| Model | `unloaded` | Модель выгружена |
| Model | `load_failed` | Ошибка загрузки |
| Model | `unload_failed` | Ошибка выгрузки |
| Model | `model_switching` | Переключение модели |
| Model | `model_failed` | Ошибка модели |
| Export | `export_available` | Экспорт доступен |
| Export | `exporting` | Экспорт результата |
| Export | `exported` | Результат экспортирован |
| Export | `export_failed` | Ошибка экспорта |
| Preview | `preview_idle` | Ожидание запроса предпросмотра |
| Preview | `preview_running` | Формирование предпросмотра |
| Preview | `preview_ready` | Предпросмотр готов |
| Preview | `preview_failed` | Ошибка предпросмотра |
| Topic | `topic_unselected` | Тематика не выбрана |
| Topic | `topic_selected` | Тематика выбрана |
| Topic | `topic_matches` | Классификация совпала с выбором |
| Topic | `topic_differs` | Классификация отличается от выбора |
| Topic | `topic_unknown` | Тематику определить не удалось |
| Storage | `writing` | Запись артефакта |
| Storage | `artifact_saved` | Артефакт сохранён |
| Storage | `write_failed` | Ошибка записи |
| LLM call | `succeeded` | Вызов успешен |
| LLM call | `llm_failed` | Вызов завершился ошибкой |
| LLM call | `llm_cancelled` | Вызов отменён |
| Injection check | `no_indicators` | Индикаторов не найдено |
| Injection check | `indicators_found` | Индикаторы найдены |
| Injection check | `check_incomplete` | Проверка не завершена |
| Glossary source | `source_available` | Внешний источник глоссария доступен |
| Glossary source | `source_unavailable` | Внешний источник глоссария недоступен |

## Автомат жизненного цикла задачи (Task)

```mermaid
stateDiagram-v2
    [*] --> configuring : документ принят, задача создана
    configuring --> language_validation : запуск [параметры заполнены]
    language_validation --> language_conflict : языки совпадают
    language_conflict --> configuring : пользователь изменил языки
    language_validation --> running : языки различны и поддерживаются
    running --> awaiting_glossary_decision : глоссарий сформирован [F-REQ-08]
    awaiting_glossary_decision --> running : принят или 300 с без действия (автопринятие)
    running --> awaiting_warning_decision : найдены индикаторы инъекции [F-REQ-19]
    awaiting_warning_decision --> running : решение «продолжить» до истечения 8 мин
    awaiting_warning_decision --> decision_timed_out : 8 мин без решения
    running --> failed : ошибка этапа
    failed --> retrying : повтор разрешён [F-REQ-21]
    retrying --> running : перезапуск с точки сбоя
    retrying --> failed : повтор неуспешен или лимит исчерпан
    running --> completed : результат проверен
    configuring --> cancel_requested : команда отмены
    language_validation --> cancel_requested : команда отмены
    running --> cancel_requested : команда отмены
    awaiting_glossary_decision --> cancel_requested : команда отмены
    awaiting_warning_decision --> cancel_requested : команда отмены
    failed --> cancel_requested : проверка не завершена [F-REQ-18, F-REQ-19]
    cancel_requested --> cancelled : backend подтвердил остановку
    completed --> [*]
    cancelled --> [*]
    decision_timed_out --> [*]

    note right of awaiting_glossary_decision
        awaiting_user — логическое суперсостояние
        для awaiting_glossary_decision
        и awaiting_warning_decision
    end note
```

Таблица переходов:

| Состояние | Событие | Условие | Результат |
|---|---|---|---|
| `configuring` | Запуск перевода | Параметры заполнены | `language_validation` |
| `language_validation` | Проверка завершена | Языки совпадают | `language_conflict` |
| `language_validation` | Проверка завершена | Языки различны и поддерживаются | `running` |
| `language_conflict` | Изменение языков | — | `configuring` |
| `running` | Глоссарий сформирован | F-REQ-08 | `awaiting_glossary_decision` |
| `awaiting_glossary_decision` | Принятие **или** 300 с без действия | Автопринятие по тайм-ауту, F-REQ-08 | `running` |
| `running` | Индикаторы инъекции | F-REQ-19 | `awaiting_warning_decision` |
| `awaiting_warning_decision` | «Продолжить» | Решение до истечения 8 мин | `running` |
| `awaiting_warning_decision` | Тайм-аут 8 мин | F-REQ-19 | `decision_timed_out` |
| `running` | Ошибка этапа | — | `failed` |
| `failed` | Повтор | Повтор разрешён, F-REQ-21 | `retrying` |
| `retrying` | Перезапуск выполнен | С точки сбойного этапа | `running` |
| `retrying` | Повтор неуспешен | Лимит повторов исчерпан | `failed` |
| `running` | Результат проверен | — | `completed` |
| Любое незавершённое | Отмена | U-REQ-09 | `cancel_requested` → `cancelled` |
| `failed` | Отмена | «Проверка не завершена», F-REQ-18/19 | `cancel_requested` |

«Начать новый перевод» из `completed`, `cancelled`, `decision_timed_out` и `failed` создаёт **новую** задачу в `configuring`; старая задача остаётся терминальной (переходом не отображается — это другой экземпляр автомата). После `cancelled` и `decision_timed_out` продолжение старого задания запрещено.

## Загрузка документа (Upload)

```mermaid
stateDiagram-v2
    [*] --> no_file
    no_file --> uploading : файл выбран
    uploading --> uploaded : передача завершена
    uploading --> upload_failed : ошибка передачи или превышен лимит
    upload_failed --> uploading : повторная загрузка
    uploaded --> document_accepted : формат поддержан, валидация пройдена
    uploaded --> document_rejected : формат или размер не прошли валидацию
    document_rejected --> no_file : сброс выбора
    document_accepted --> [*] : создание задачи → Task.configuring
```

## Этапы обработки (Stages)

```mermaid
stateDiagram-v2
    [*] --> assessing_document
    assessing_document --> extracting_document : документ цифровой
    assessing_document --> blocked_ocr_required : образ, цифрового слоя нет
    blocked_ocr_required --> recognizing_text : пользователь подтвердил OCR
    blocked_ocr_required --> [*] : отказ от OCR → Task.awaiting_user / Task.failed
    extracting_document --> recognizing_text : текстовый слой отсутствует
    extracting_document --> checking_document : текст извлечён
    recognizing_text --> checking_document : OCR завершён
    checking_document --> blocked_content_loss : потеря содержимого выше порога
    checking_document --> cleaning_document : содержимое полно
    blocked_content_loss --> cleaning_document : пользователь принял потери
    blocked_content_loss --> [*] : отказ → Task.awaiting_user / Task.failed
    cleaning_document --> classifying_topic : представление очищено
    classifying_topic --> building_glossary : тематика определена или пропущена
    building_glossary --> segmenting : глоссарий сформирован
    segmenting --> translating : сегменты готовы
    translating --> postprocessing : все сегменты переведены
    postprocessing --> [*] : результат сформирован → проверка результата в Task

    note right of assessing_document
        Ошибка любого этапа → Task.failed.
        Стрелки не рисуются ради читаемости
    end note
```

Правила:

- Блокировки `blocked_*` — состояния конвейера; решение о разблокировке принимает пользователь, задача переходит в `awaiting_user`. В MVP ожидание решения по блокировке **бессрочно** (тайм-аут не задан); оформление требования о тайм-ауте — отдельной задачей.
- Порог потери содержимого в `checking_document` — пост-MVP: выносится в отдельное F-REQ с метрикой (доля потерянных блоков). В MVP блокировка по потере содержимого не настраивается порогом.

## Глоссарий (Glossary)

```mermaid
stateDiagram-v2
    [*] --> editing_dirty : глоссарий сформирован, открыт для правок
    editing_dirty --> saving_glossary : команда сохранения
    saving_glossary --> editing_saved : запись успешна
    saving_glossary --> editing_dirty : ошибка записи (Storage.write_failed)
    editing_saved --> editing_dirty : новые правки → запуск снова заблокирован
    editing_saved --> approving_glossary : команда принятия
    approving_glossary --> glossary_accepted : принятие подтверждено → Task.running
    approving_glossary --> approval_failed : ошибка принятия
    approval_failed --> editing_saved : возврат к сохранённой редакции

    note right of saving_glossary
        Журнал версий: успешное сохранение → version_saved,
        принятие версии → version_approved
    end note
```

Автомат активен, пока задача находится в `awaiting_glossary_decision`. Сохранение глоссария не запускает перевод; после изменения уже сохранённой редакции запуск снова блокируется до сохранения. Автопринятие по 300 с относится к автомату Task и означает, что текущая редакция глоссария принимается без действий пользователя.

## Модель (Model)

```mermaid
stateDiagram-v2
    [*] --> unloaded
    unloaded --> loading : запрос на модель
    loading --> model_ready : загрузка успешна
    loading --> load_failed : не хватило памяти / ошибка runtime
    load_failed --> loading : повтор после освобождения памяти
    load_failed --> unloaded : сброс
    model_ready --> model_in_use : задача запрашивает инференс
    model_in_use --> model_ready : инференс завершён
    model_in_use --> model_failed : ошибка вызова (LLM.llm_failed)
    model_failed --> model_ready : восстановление
    model_failed --> unloading : модель не восстановима
    model_ready --> unloading : выгрузка [пост-MVP, U-REQ-09.1]
    unloading --> unloaded : модель выгружена
    unloading --> unload_failed : ошибка выгрузки
    unload_failed --> unloaded : принудительный сброс
    model_ready --> model_switching : смена модели [нет активной задачи]
    model_switching --> loading : старая выгружена, загрузка новой
    model_switching --> model_failed : ошибка переключения
```

Принятое ограничение: `model_switching` недопустим, пока задача в `running`, — переключение только между задачами. Каждый этап привязан к своей модели на время выполнения задачи.

## Экспорт и предпросмотр (Export, Preview)

```mermaid
stateDiagram-v2
    [*] --> export_available : Task.completed
    export_available --> exporting : команда экспорта
    exporting --> exported : экспорт завершён
    exporting --> export_failed : ошибка экспорта
    export_failed --> exporting : повтор экспорта
    exported --> exporting : повторный экспорт (другой формат)
```

```mermaid
stateDiagram-v2
    [*] --> preview_idle : Task.completed
    preview_idle --> preview_running : запрос предпросмотра
    preview_running --> preview_ready : предпросмотр сформирован
    preview_running --> preview_failed : ошибка формирования
    preview_failed --> preview_running : повтор
    preview_ready --> preview_idle : новый запрос
```

Экспорт имеет собственный статус, независимый от задачи: ошибка экспорта не переводит готовый перевод в состояние ошибки обработки. Экспорт неполного результата допускается только по отдельному действию и с предупреждением по F-REQ-14.

## Прочие автоматы

Тематика (Topic) — работает совместно с этапом `classifying_topic`:

```mermaid
stateDiagram-v2
    [*] --> topic_unselected
    topic_unselected --> topic_selected : выбор пользователем
    topic_selected --> topic_matches : классификация совпала с выбором
    topic_selected --> topic_differs : классификация отличается
    topic_differs --> topic_selected : пользователь уточнил выбор
    topic_unselected --> topic_unknown : классификация не смогла определить
    topic_unknown --> topic_selected : ручной выбор
```

Вызов LLM:

```mermaid
stateDiagram-v2
    [*] --> succeeded : ответ получен
    [*] --> llm_failed : ошибка вызова
    [*] --> llm_cancelled : отмена во время вызова
```

Хранение артефакта (Storage) и внешний источник глоссария:

```mermaid
stateDiagram-v2
    [*] --> writing : команда сохранения
    writing --> artifact_saved : запись успешна
    writing --> write_failed : ошибка записи
    write_failed --> writing : повтор
```

```mermaid
stateDiagram-v2
    source_unavailable --> source_available : health-check успешен
    source_available --> source_unavailable : health-check неуспешен
```

Проверка на инъекции:

```mermaid
stateDiagram-v2
    [*] --> no_indicators : проверка пройдена → продолжение
    [*] --> indicators_found : → Task.awaiting_warning_decision
    [*] --> check_incomplete : → Task.failed (повтор и отмена доступны)
```

## Общая диаграмма (агрегатор)

Уровень «контейнеров»: каждый блок — автомат, раскрытый отдельной диаграммой выше; показаны только события между автоматами.

```mermaid
stateDiagram-v2
    direction LR
    state "Загрузка документа (Upload)" as UPLOAD
    state "Жизненный цикл задачи (Task)" as TASK
    state "Этапы обработки (Stages)" as STAGES
    state "Глоссарий (Glossary)" as GLOSSARY
    state "Модель (Model)" as MODEL
    state "Экспорт (Export)" as EXPORT
    state "Предпросмотр (Preview)" as PREVIEW

    [*] --> UPLOAD
    UPLOAD --> TASK : document_accepted → создание задачи
    TASK --> STAGES : language_validation пройдена → запуск конвейера
    STAGES --> GLOSSARY : building_glossary завершён → awaiting_glossary_decision
    GLOSSARY --> TASK : glossary_accepted или автопринятие → running
    STAGES --> TASK : индикаторы инъекции → awaiting_warning_decision
    STAGES --> TASK : ошибка этапа → failed; отмена → cancel_requested
    TASK --> MODEL : этапы запрашивают инференс
    MODEL --> TASK : model_failed → failed
    STAGES --> TASK : postprocessing завершён, результат проверен → completed
    TASK --> EXPORT : completed → export_available
    TASK --> PREVIEW : completed → preview_idle
    TASK --> [*] : completed / cancelled / decision_timed_out

    note right of MODEL
        Model — разделяемый ресурс между задачами.
        Отмена задачи не выгружает модель (MVP);
        переключение модели — только между задачами
    end note
```

## Кнопки

«Начать» доступна в `configuring` при заполненных параметрах; «Повторить» — только в `failed`, если повтор разрешён. В состояниях ожидания доступны действия соответствующего решения, а отмена остаётся доступной до начала её выполнения. В `failed` отмена не предоставляется; исключение — «Проверка не завершена» по F-REQ-18, F-REQ-19, где доступны повтор и отмена. «Начать новый перевод» доступна в `completed`, `cancelled`, `decision_timed_out` и `failed`: создаётся новое задание в `configuring`, старое остаётся терминальным.

Сохранение глоссария не запускает перевод; после изменения уже сохранённой редакции запуск снова блокируется до сохранения.

## Отображение событий backend

UI показывает `task_id`, текущее состояние, этап и фактический прогресс; источником истины является backend, а не таймер страницы. Запрос отмены (`cancel_requested`) отображается отдельно от подтверждённой остановки (`cancelled`). Сроки и допустимость команд проверяет backend; конкурирующие команды приводят не более чем к одному допустимому переходу.

## Отмена и ресурсы модели

В MVP отмена запрещает продолжение задания, но не требует выгрузки модели из runtime. Автоматическая выгрузка после отмены относится к U-REQ-09.1 и реализуется после MVP. Переключение модели допустимо только при отсутствии активной задачи.

## Перезапуск приложения

Сохранность артефактов не означает автоматического возобновления задания. Восстановление workflow после перезапуска рассматривается отдельно в ADR-002.

## Действия пользователя { #действия-пользователя }

| Действие | Доступно в состояниях | Команда backend | Требование |
|---|---|---|---|
| Загрузить документ | до создания задания (Upload) | загрузка → валидация | U-REQ-01, U-REQ-03, F-REQ-02 |
| Выбрать языки и тематику | `configuring` | обновление параметров | F-REQ-00, U-REQ-06 |
| Запустить перевод | `configuring` с валидными параметрами | start → `language_validation` | F-REQ-00 |
| Наблюдать этапы и прогресс | `running`, ожидания | — (только чтение) | F-REQ-06, U-REQ-04 |
| Решить предупреждение безопасности | `awaiting_warning_decision` | continue / cancel; 8 минут → `decision_timed_out` | F-REQ-19 |
| Принять глоссарий | `awaiting_glossary_decision` | approve (или автопринятие через 300 с) | F-REQ-08 |
| Редактировать глоссарий | автомат Glossary: `editing_dirty` / `editing_saved` | сохранение без запуска; новые правки блокируют запуск | F-REQ-08 |
| Повторить этап | `failed` | retry → `retrying` | F-REQ-21 |
| Отменить задание | `configuring`, `running`, ожидания; при «Проверка не завершена» — `failed` | cancel → `cancel_requested` | U-REQ-09, F-REQ-18, F-REQ-19 |
| Начать новый перевод | `completed`, `cancelled`, `decision_timed_out`, `failed` | создание новой задачи → `configuring` | U-REQ-05, U-REQ-09, F-REQ-19 |
| Скачать результат / отчёт | результат — `completed`; отчёт — `completed`, `failed`, `cancelled`, `decision_timed_out` | export (автомат Export) | F-REQ-14, U-REQ-10, U-REQ-11 |
| Просмотреть расход токенов | после завершённых этапов с LLM | чтение | U-REQ-08 |

## Согласование с предыдущей редакцией

Переименования относительно прежнего наброска:

| Прежнее имя | Каноническое имя |
|---|---|
| `ready` | `configuring` (+ новые `language_validation`, `language_conflict`) |
| `cancelling` | `cancel_requested` |
| `expired` | `decision_timed_out` |
| `waiting_glossary` | `awaiting_glossary_decision` |
| `waiting_security` | `awaiting_warning_decision` |
| `editing_glossary` | автомат Glossary: `editing_dirty` / `editing_saved` |
| переход `failed → running` | состояние `retrying` между ними |

Правки формулировок требований (предложение, отдельной задачей): F-REQ-19 привязать к `awaiting_warning_decision` / `decision_timed_out`; F-REQ-08 — к `awaiting_glossary_decision` и автопринятию; F-REQ-21 — к `retrying` с лимитом повторов параметром; U-REQ-09 — к паре `cancel_requested` / `cancelled`.

Решение оформить ADR: «Канонические имена состояний runtime-автоматов и их связь с LangGraph State». Статус: proposed.

## Проверка

Проверяются допустимые и запрещённые переходы, оба тайм-аута (8 мин и 300 с), автопринятие глоссария, повтор через `retrying`, отмена из всех допустимых состояний и конкурирующие команды. Отдельно проверяется запрет `model_switching` при активной задаче и бессрочное ожидание решения по блокировкам `blocked_*`. UI-тесты подтверждают соответствие отображения состоянию backend.

## Связанные материалы

- F-REQ-08, F-REQ-14, F-REQ-19, F-REQ-21.
- U-REQ-04, U-REQ-05, U-REQ-09.
- TS-07…09.
- [Модель backend](05-building-blocks.md).
- [ADR-002](../adr/ADR-002-resume.md).
