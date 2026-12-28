<p align="center"><a href="README.md" lang="en">English</a> &nbsp; / &nbsp; <a href="README_RU.md" lang="ru">Русский</a></p>

<p align="center"><img src="assets/cover.png" width="100%" alt="Array Workshop Lite"></p>

<p align="center">
  <img src="assets/blender.svg" alt="Blender 4.2+">
  <a href="CHANGELOG.md"><img src="assets/version.svg" alt="Version 1.0.0"></a>
  <a href="LICENSE"><img src="assets/license.svg" alt="License GPL-3.0-or-later"></a>
  <a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases/latest/download/ArrayWorkshopLite.zip"><img src="assets/free.svg" alt="Free Download"></a>
</p>

<p align="center"><a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases/latest/download/ArrayWorkshopLite.zip"><img src="assets/download-ru.svg" alt="Скачать Array Workshop Lite" width="374"></a></p>

<p align="center">
  <a href="#practice">Руководства</a> &nbsp; · &nbsp;
  <a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/raw/main/examples/ArrayWorkshopLite.blend">Учебная сцена</a> &nbsp; · &nbsp;
  <a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues/new?template=bug_report.yml">Сообщить об ошибке</a> &nbsp; · &nbsp;
  <a href="README.md">English</a>
</p>

# Array Workshop Lite

Array Workshop Lite - бесплатный аддон для Blender, который позволяет работать с отдельными копиями в модификаторе Array. Например, можно оставить проём в ограждении, настроить расстояние между секциями, а затем разделить их на объекты и повернуть каждый вокруг своей точки привязки.

## Exclude

Скрывайте отдельные копии без применения модификатора. Так можно убрать доску из забора, оставить проход между колоннами или освободить место на полке.

- Нажмите **Pick to Exclude** и выберите копии в окне 3D-вида. Повторный щелчок снимает выделение. Для выбора диапазона щёлкните по первой копии, затем с зажатым **Shift** по последней.
- Нажмите **Enter**, чтобы подтвердить выбор, или **Esc**, чтобы отменить его. **Ctrl+Z** отменяет последний щелчок.
- Для выбора по номерам введите в **Numbers** список или диапазон, например `2, 4-6`, и нажмите **Exclude**. Нумерация начинается с 1.
- **Restore** возвращает выбранные копии, а **Restore All** снимает все исключения в активном массиве. Номера оставшихся копий сохраняются при изменении количества (**Count**) и шага массива.

![Выбор копий 3 и 8, подтверждение исключений и восстановление ряда](assets/exclude.gif)

## Split Array

Каждая видимая копия становится отдельным объектом со своей локальной точкой привязки. Несвязанные части одной копии остаются в одном объекте. Аддон пропускает скрытые позиции. Если в ряду из десяти копий скрыты две, получится восемь объектов.

- **Independent** создаёт для каждого объекта отдельный меш. Можно изменить край одной доски, оставив остальные без изменений.
- **Linked** создаёт объекты с общим мешем. Правки геометрии отразятся на всех связанных досках, но каждую из них можно отдельно перемещать, поворачивать и масштабировать.

![Разделение массива на десять независимых объектов и подъём каждой второй копии по оси Z](assets/split-array.gif)

### Keep Original

Перед разделением включите **Settings → Keep Original**. Аддон сохранит скрытый оригинал с редактируемым модификатором Array. Чтобы снова видеть его в окне 3D-вида и на рендере, включите значки глаза и камеры в Outliner. Если настройка выключена, исходный объект станет первым видимым элементом результата.

### Custom Names

В разделе **Settings** включите **Custom Names**, задайте шаблон **Pattern** и начальный номер **Start**. Видимые копии получат последовательные номера без пропусков. Одна группа знаков `#` задаёт разрядность номера, а `{name}` подставляет имя исходного объекта.

| Шаблон | Начало | Первые три объекта |
| :--- | :---: | :--- |
| `Fence_##` | 1 | `Fence_01`, `Fence_02`, `Fence_03` |

## Установка

> [!IMPORTANT]
> Для установки скачайте **[ArrayWorkshopLite.zip](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases/latest/download/ArrayWorkshopLite.zip)** из списка **Assets** в [Releases](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases). Архивы **Source code** и **Code → Download ZIP** содержат весь репозиторий и не подходят для установки расширения через Blender.

1. Скачайте установочный ZIP по ссылке выше. Не распаковывайте его.
2. Откройте Blender 4.2 или новее.
3. Перейдите в **Edit → Preferences → Add-ons**.
4. Откройте меню в правом верхнем углу и выберите **Install from Disk**.
5. Выберите `ArrayWorkshopLite.zip` и подтвердите установку.
6. Если нужно, включите **Array Workshop Lite**.
7. В режиме **Object Mode** выделите меш с модификатором Array. Наведите курсор на окно 3D-вида, нажмите **N** и откройте вкладку **Array Workshop Lite**.

Если на объекте несколько массивов, выберите нужный в разделе **Settings**.

<a name="practice"></a>

## Руководства и учебная сцена

[Руководство на английском (PDF)](docs/ArrayWorkshopLite-Guide-EN.pdf) · [Руководство на русском (PDF)](docs/ArrayWorkshopLite-Guide-RU.pdf) · [Учебная сцена Blender](examples/ArrayWorkshopLite.blend) · [Скачать .blend](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/raw/main/examples/ArrayWorkshopLite.blend)

Оба руководства описывают полную версию Array Workshop. Возможности Lite отмечены зелёными значками **LITE**.

Откройте `ArrayWorkshopLite.blend` с включённым параметром **Load UI**. В верхних рядах **Example** показаны готовые примеры. Для упражнений выберите редактируемые объекты в нижних рядах **Practice**.

| Упражнение | Что сделать в сцене | Руководство |
| :--- | :--- | :---: |
| **01 Exclude** | Выберите **01 Mochi**, введите `3, 8` в **Numbers** и нажмите **Exclude**. Верните копии через **Restore All** и повторите задание с пипеткой. | стр. 5 |
| **02 Split Array** | Выберите **02 Mochi**. Включите **Keep Original** и **Custom Names**, задайте шаблон `Mochi_##` и начальный номер 1. Нажмите **Independent** и поднимите каждую вторую копию по оси Z. Отмените изменения и сравните с **Linked**. | стр. 1, 6 |

## Сравнение Lite и Full

| Возможность | Lite | Full |
| :--- | :---: | :---: |
| Разделение массива (Split Array) | ✓ | ✓ |
| Независимые объекты (Independent) | ✓ | ✓ |
| Связанные объекты (Linked) | ✓ | ✓ |
| Сохранение оригинала (Keep Original) | ✓ | ✓ |
| Имена по шаблону (Custom Names) | ✓ | ✓ |
| Скрытие копий (Exclude) | ✓ | ✓ |
| Выбор копий для Exclude в 3D-виде | ✓ | ✓ |
| Извлечение копий (Extract) | - | ✓ |
| Замена копий (Replace) | - | ✓ |
| Двумерные и трёхмерные массивы | - | ✓ |
| Массив из группы объектов | - | ✓ |
| Подгонка под плоскость | - | ✓ |
| Соты и кирпичная кладка | - | ✓ |
| Массив вдоль кривой | - | ✓ |
| Варианты моделей | - | ✓ |
| Варианты материалов | - | ✓ |
| Варианты UV-развёртки | - | ✓ |

### Полная версия

В полной версии Array Workshop можно подогнать ряды под плоскость, распределить копии вдоль кривой или заменить отдельные модели. Также доступны вариации материалов и UV-развёртки внутри одного массива.

[![Получить полную версию](assets/full-ru.svg)](https://boosty.to/catherinegauss/posts/3b01d80f-053a-4a8c-9887-d7b1d00f0323?share=post_link)

## Совместимость

- **Blender 4.2 и новее** с классическим модификатором Array. В Blender 5.x также поддерживается встроенный Array на основе нод.
- Аддон работает без интернета и использует библиотеки Python из комплекта Blender. Дополнительные зависимости не требуются.

### Известные ограничения

- Используйте локальный статический меш. Отключите **Merge** и уберите торцевые элементы (Caps). Для **Split Array** оба смещения UV в классическом Array должны быть равны нулю.
- Пипетка работает с последним видимым Array в стеке. Для предыдущих массивов указывайте номера в **Numbers**.
- Исключения хранятся во вспомогательных модификаторах Geometry Nodes. Оставляйте модификаторы **AT** рядом с их массивом. **Restore All** удаляет их. Если вы удалили массив вручную, используйте **Clean Up Orphan Helpers**.
- Lite блокирует редактирование объектов с дополнительными эффектами массива или сохранёнными настройками моделей и поверхностей полной версии. Если стек модификаторов может повлиять на результат, в панели появится подсказка. Сохраняйте сцену перед операциями с большими массивами.

## Поддержка и обратная связь

[Сообщить об ошибке](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues/new?template=bug_report.yml) · [Предложить функцию](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues/new?template=feature_request.yml) · [Все обращения](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues)

Укажите версии Blender и аддона, операционную систему и шаги для воспроизведения ошибки. Уберите личные данные со снимков экрана и из журналов.

## Лицензия

Код аддона распространяется по лицензии [GPL-3.0-or-later](LICENSE), указанной в [манифесте расширения](array_workshop_lite/blender_manifest.toml). Эта лицензия на код не предоставляет прав на использование обложек, иллюстраций, анимаций, документации, учебной сцены и её моделей.
