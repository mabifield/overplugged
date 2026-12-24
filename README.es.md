# 🎸 Overplugged

[English](README.md) · **Español**

**Tus propias canciones, un editor de partituras y multijugador para *Rock Band Unplugged* (PSP), en PPSSPP.**

*Rock Band Unplugged* salió para PSP en 2009: tocas tú solo la batería, el bajo, la guitarra y la voz, saltando de uno a
otro. Su tienda de canciones ya no existe y nunca tuvo multijugador para tocar la misma canción a la vez. Este proyecto
le añade las dos cosas:

- 🎵 **Canciones nuevas:** arrastras un mp3 y el programa escribe la partitura de los cuatro instrumentos.
- ✏️ **Un editor** para retocar esa partitura, o hacerla entera a mano.
- 🎮 **Multijugador para dos**, en equipo (**COOP**) o a competir (**VERSUS**), en la red de casa, dentro del menú del propio juego.
- 🔁 **Modo práctica:** repite en bucle el trozo que se te atraganta.

![El menú principal del juego, con la fila MULTIJUGADOR](docs/img/menu.jpg)

> *Overplugged* se llamaba antes **RBU Custom Songs**. Es el mismo proyecto y los enlaces viejos siguen funcionando.

**[⬇️ Descargar la última versión](https://github.com/mabifield/overplugged/releases/latest)**

---

## Índice

- [Qué necesitas](#qué-necesitas)
- [Instalación](#instalación)
- [Tu primera canción](#tu-primera-canción)
- [El importador](#el-importador)
- [El editor](#el-editor)
- [El multijugador](#el-multijugador)
- [El modo práctica](#el-modo-práctica)
- [Problemas habituales](#problemas-habituales)
- [Cómo funciona por dentro](#cómo-funciona-por-dentro)
- [Licencia y créditos](#licencia-y-créditos)
- [Aviso](#aviso)

## Qué necesitas

| | Para tocar | Para crear canciones |
|---|---|---|
| **El juego**, versión **europea (ULES01243)** | ✅ | ✅ |
| **PPSSPP** (Windows, Steam Deck o Linux) | ✅ | Para probarlas |
| **Windows 10 u 11 de 64 bits** | | ✅ |
| **Al menos una canción DLC oficial** instalada, en cada consola | ✅ Para las customs | ✅ |
| **El DLC «Constant Motion»** (Dream Theater), que sirve de plantilla | | ✅ |
| **Internet** | | Solo la primera vez |

- **Aquí no hay ni juego ni canciones.** Tienes que poner los tuyos.
- Con otras versiones, como la americana, **no** funciona.
- La tarjeta gráfica es opcional, pero se nota mucho: 1-2 minutos por canción en vez de 20-30.
- En Android se pueden copiar las canciones a mano, pero está sin probar a fondo.

## Instalación

En la [página de descargas](https://github.com/mabifield/overplugged/releases/latest) hay dos archivos. Elige según lo que quieras hacer:

| Archivo | Para quién |
|---|---|
| `Overplugged-v….zip` | Quieres **crear canciones**. Es la herramienta completa y ya trae los plugins. |
| `Plugins-PPSSPP-….zip` | Solo quieres **jugar**: canciones que te han pasado, multijugador y práctica. |

### A) La herramienta completa (Windows)

1. Clic derecho en el `.zip` → **Propiedades** → marca **Desbloquear** → Aceptar.
2. Descomprímelo en una carpeta **corta**, por ejemplo `C:\RBU`. Si la ruta es muy larga, Windows da error.
3. Abre **`Abrir Overplugged.bat`**. Se abre una página en tu navegador que comprueba si tu PC lo tiene todo.
   Si Windows avisa, pulsa *Más información* → *Ejecutar de todas formas*.

No se instala nada: todo va dentro de esa carpeta. La primera vez que importes un audio se descarga el separador de
instrumentos (~700 MB) y, si tu tarjeta gráfica sirve, lo necesario para usarla (1-2,5 GB).

### B) Solo los plugins (Steam Deck, Linux u otro PC)

1. Descomprime el `.zip` y **cierra PPSSPP**.
2. Ejecuta el instalador:
   - **Windows:** doble clic en `Instalar en Windows.bat`.
   - **Steam Deck o Linux:** en el modo Escritorio, clic derecho en `Instalar en Steam Deck o Linux.sh` →
     *Ejecutar en Konsole*. También vale `bash "Instalar en Steam Deck o Linux.sh"` en una terminal.
3. Abre el juego. Si en el menú principal pone **MULTIJUGADOR** donde estaba la tienda, ya está.

El instalador copia los plugins y activa en PPSSPP los plugins y la red. Para hacerlo a mano, descomprime
`Plugins (instalar una vez).zip` en la carpeta *memstick* de PPSSPP y activa *Ajustes → Sistema → Plugins* y
*Ajustes → Redes → Habilitar redes/WLAN*.

### Actualizar

Cierra el programa y arrastra el `.zip` nuevo encima de **`Actualizar.bat`**. Tus canciones y proyectos se conservan. En
las consolas, vuelve a ejecutar el instalador de los plugins.

## Tu primera canción

1. Llama al archivo **`Artista - Título.mp3`**: de ahí salen los nombres que verás en el juego.
2. Arrástralo a la página y espera a que termine.
3. Si quieres, ábrela en el editor y retócala.
4. Pulsa **Pasar a PPSSPP**. Si juegas en otro aparato, descomprime en su *memstick* el `.zip` de la canción, que está
   en la carpeta `RELEASES`.
5. Arranca el juego desde el menú, **no desde un estado guardado**. La canción sale en la lista, con un icono «C».

Para quitar una canción, borra su carpeta `PSP/GAME/ULES01243/MUSIC/Z<NOMBRE>`.

## El importador

![La página para importar canciones](docs/img/importador.jpg)

Convierte una canción en algo que el juego entiende. Acepta:

- **Un audio suelto** (mp3, ogg, flac, wav): separa los instrumentos y escribe la partitura escuchándolos.
- **Una canción de Clone Hero o Rock Band** (carpeta con `notes.chart` o `notes.mid`): usa su partitura. Si le falta un
  instrumento, lo escribe el programa.
- **Un paquete de Rock Band 3** (`rb3con`).
- **Una canción ya hecha para este juego**, para poder editarla.

Crea las cuatro dificultades (Fácil, Medio, Difícil y Experto) y la vista previa de la lista. Lo que puedes ajustar:

| Opción | Para qué sirve |
|---|---|
| **Separar instrumentos** | *Preciso* (RoFormer) suena mejor. *Rápido* (Demucs) tarda ~2 min en cualquier PC, pero la guitarra sale peor. |
| **Exigencia** | Cuántas notas pone. `1` es lo normal, `1,2` pone menos (va bien con metal) y `0,8` pone más. |
| **Dificultad de cada pista** | Más sencilla o más completa, instrumento por instrumento. |
| **Uso del procesador** | Bájalo si el PC se calienta mucho. |

La partitura automática es un buen punto de partida, **no es perfecta**. Para eso está el editor.

## El editor

![El editor con la vista de autopista](docs/img/editor-autopista.jpg)

Se abre en el navegador al hacer clic en una de tus canciones. Al guardar, deja la canción lista para el juego.

- **Tres vistas:** plana, autopista (con la misma cámara y velocidad que el juego) y multipista.
- **Notas:** clic para poner, arrastrar para mover o alargar, clic derecho para borrar. Con deshacer, copiar y pegar.
- **Cantidad y variedad:** quita las notas menos importantes o cambia los botones repetidos con una barra.
- **Generar:** vuelve a escribir una pista, o trae una de otra partitura (por ejemplo, el piano a la guitarra).
- **Modo rápido:** graba las notas tocando al ritmo, con el teclado (`E R I O`) o con un mando.
- **Jugar** (`J`): prueba la pista con el teclado o con un mando y te da una nota de 0 a 100.
- **Ayudas animadas:** deja el ratón sobre una opción y una animación corta te enseña qué hace.
- **Solos y efectos:** marca los solos y pon los efectos de pantalla del juego donde quieras.
- **Canción:** título, artista, género, dificultad de la lista, vista previa y volumen.

![El editor con la vista multipista](docs/img/editor-multipista.jpg)

Los atajos están en la pestaña **Atajos** del propio editor. Los que más vas a usar: `Espacio` (reproducir), `V` (cambiar
de vista), `Ctrl+Z` (deshacer) y `Ctrl+S` (guardar).

## El multijugador

Dos personas tocan la misma canción a la vez, cada una con sus instrumentos y en su consola: en equipo (**COOP**) o una
contra otra (**VERSUS**).

**Para empezar**

1. Las dos consolas necesitan los plugins **de la misma versión** (la 1.1 no se conecta con la 1.0) y estar en la **misma red Wi-Fi**. No
   hay que escribir ninguna IP. Por internet no funciona.
2. En el menú principal: **MULTIJUGADOR**. Uno elige **CREAR PARTIDA** y el otro **UNIRSE A UNA PARTIDA**.
3. El anfitrión elige canción y dificultad, y os repartís los instrumentos.
4. Si al otro le falta una canción custom, **se le envía sola**. Al acabar decide si se la queda. Las canciones del juego
   y los DLC no se envían: los tenéis que tener los dos.

![El reparto de instrumentos, con COOP y VERSUS arriba](docs/img/reparto.jpg)

**COOP o VERSUS** (lo cambia el anfitrión en el reparto, con **L** y **R**)

| | COOP | VERSUS |
|---|---|---|
| **Puntos, multiplicador y estrellas** | De los dos: si uno falla, perdéis la racha los dos | Cada uno los suyos |
| **Si alguien cae** (sin *SIN FALLO*) | Se acaba la canción para los dos | Quien cae, pierde, y el otro sigue tocando |
| **Solos** | Los toca el dueño del instrumento | Igual, y el otro sigue con sus notas |
| **Al terminar** | Los puntos del equipo y lo que ha puesto cada uno | Quién gana y por qué |

| Final de COOP | Final de VERSUS |
|---|---|
| ![Resumen de COOP con cinco estrellas de diamante](docs/img/final-coop.jpg) | ![Resumen de VERSUS con el ganador](docs/img/final-versus.jpg) |

**Estrellas de diamante** (COOP, en Experto): si pasáis un 5 % de las doradas, las cinco se vuelven de diamante. También salen
en el resumen y, mientras estéis conectados, en la lista de canciones.

**Qué más podéis elegir en el reparto**

| Opción | Qué hace |
|---|---|
| **Modo normal** | Como el juego de siempre, a medias. Con *SIN FALLO* no se puede perder. |
| **Calentamiento** | Sin frases: tocáis todas vuestras notas. No se puede perder. |
| **Supervivencia** | Solo en COOP. Se puede perder, y podéis saltar a cualquier instrumento que esté libre. |
| **Duelo de solos** | En los solos tocáis los dos lo mismo, y gana el de mayor porcentaje. |
| **Caos** | Cada poco sale un efecto al azar: niebla, turbo, botones del revés, una bomba que os vais pasando… |
| **Setlist por turnos** | Una canción la elige uno y la siguiente, el otro. |

**Mientras tocáis**

![El panel de ayuda de SELECT](docs/img/ayuda.jpg)

En COOP, toca **SELECT** y elige con la cruceta (en VERSUS solo enseña el marcador):

- **►** cambiaros los instrumentos.
- **▼** darle parte de tu éxtasis.
- **◄** cuenta atrás para activar el éxtasis a la vez. Con el multiplicador al máximo, vale **×20**.
- **▲** pedir socorro.

**START** pausa a los dos. En la pausa también puedes cambiar tus controles. Al terminar sale un resumen con los puntos
y los aciertos.

## El modo práctica

![El panel del modo práctica](docs/img/practica.jpg)

Si fallas una canción jugando solo, elige **PRÁCTICA** en esa misma pantalla. Escoge el trozo (por defecto, donde has
fallado) y se repite en bucle, sin poder perder. Con **SELECT** cambias de trozo, y con **START** sales desde ese panel.

## Problemas habituales

- **No sale la fila MULTIJUGADOR.** Activa *Plugins* en PPSSPP, comprueba que el juego es el europeo y arráncalo desde
  cero, sin cargar un estado guardado.
- **La canción no sale en la lista.** Su carpeta `Z…` tiene que estar en `PSP/GAME/ULES01243/MUSIC`.
- **Las consolas no se encuentran.** Tienen que estar en la misma Wi-Fi. Las redes «de invitados» suelen aislar los
  aparatos entre sí. En Windows, permite PPSSPP en el cortafuegos.
- **«No tienes esta canción».** Es un DLC que le falta a tu compañero.
- **«Canción dañada».** Tu copia está mal: acepta y se borra y se descarga otra vez del anfitrión.
- **«Te falta un DLC oficial».** El juego solo enseña las customs si esa consola tiene instalada al menos una canción DLC oficial.
- **Error al descomprimir.** Usa una carpeta más corta (`C:\RBU`) o 7-Zip.
- **No encuentra la plantilla.** Falta el DLC «Constant Motion». La página te dice qué archivo copiar y adónde.

## Cómo funciona por dentro

1. **Separar:** la canción se divide en batería, bajo, guitarra y voz.
2. **Transcribir:** un modelo entrenado con las partituras del propio juego decide dónde va cada nota.
3. **Adaptar:** se reparte en cuatro botones y cuatro dificultades, con los límites de las canciones oficiales.
4. **Compilar:** se generan los archivos que lee el juego.

En PPSSPP, el plugin `rbcustoms` carga las canciones y `rbmulti` pone el multijugador y la práctica. No se modifica
ningún archivo del juego.

| Carpeta | Contenido |
|---|---|
| `tools/` | El importador, el editor y lo que monta la versión portable |
| `plugin/` | Código de `rbcustoms` (C) |
| `lab/` | Pruebas automáticas con PPSSPP |

El código del multijugador está en [su propio repositorio](https://github.com/mabifield/overplugged-multiplayer).

## Licencia y créditos

El código propio tiene [licencia MIT](LICENSE). Gracias a **maodus**: sus
[UnpluggedDeluxe](https://github.com/maodus/UnpluggedDeluxe), [ATMTool](https://github.com/maodus/ATMTool) y
[mid2rbu](https://github.com/maodus/mid2rbu) abrieron el camino de las canciones propias en este juego. Lo que la licencia
no cubre está en [THIRD_PARTY.md](THIRD_PARTY.md) (en inglés).

## Aviso

Proyecto de aficionados, sin ánimo de lucro y sin relación con Harmonix, MTV Games, Electronic Arts, Sony ni PPSSPP.
*Rock Band* es una marca de sus dueños. No se incluyen el juego, sus DLC ni canciones. Usa tus propias copias y
música que tengas derecho a usar.

Hecho con ayuda de IA (Claude).
