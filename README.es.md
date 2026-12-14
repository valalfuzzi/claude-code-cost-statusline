**Español** · [English](README.md)

![claude-code-cost-statusline](assets/banner.png)

# Barra de costo para Claude Code

Una línea de estado para Claude Code que muestra el modelo, cuánto contexto llevas usado y cuánto te queda, y lo que van costando esta sesión y el día de hoy.

![Claude Code con la línea de estado abajo: modelo, 84k/200k tokens, 58% left, session $1.23, today $6.80 (números inventados)](assets/example.png)

## El problema que resuelve

Claude Code te dice el costo de una sesión a la vez, y solo si se lo preguntas. Si abres varios chats al día, no ves el total hasta que llega la factura, y no notas que el contexto se está llenando hasta que se compacta solo. Esto deja los dos números en pantalla todo el tiempo.

## Cómo instalarlo

Necesitas Python 3 (macOS y casi todos los Linux ya lo traen).

1. Descarga el archivo en tu carpeta de Claude:
   ```bash
   curl -o ~/.claude/cost_statusline.py https://raw.githubusercontent.com/valalfuzzi/claude-code-cost-statusline/main/cost_statusline.py
   ```
2. Dale permiso para correr como programa:
   ```bash
   chmod +x ~/.claude/cost_statusline.py
   ```
3. Abre `~/.claude/settings.json` (créalo si no existe) y agrega la parte de `statusLine`. Si el archivo ya tiene otros ajustes, ponla junto a ellos, separada por una coma. Si ya tiene un `statusLine`, reemplázalo.
   ```json
   {
     "statusLine": {
       "type": "command",
       "command": "~/.claude/cost_statusline.py"
     }
   }
   ```

**Sabrás que funcionó cuando** la línea aparezca abajo en Claude Code apenas guardes el archivo. Los costos se empiezan a sumar desde ese momento. En Windows (sin probar), usa `"command": "python ~/.claude/cost_statusline.py"`.

## Qué significa cada número

La línea sale en inglés (`left`, `session`, `today`):

- **84k/200k**: los tokens que hay ahora en la ventana de contexto, sobre el máximo del modelo.
- **58% left**: el espacio que le queda al chat antes de que Claude Code lo compacte, según la propia cifra de Claude Code. Verde, amarillo por debajo de 30% y rojo por debajo de 10%.
- **session**: el costo que Claude Code reporta para este chat. Es un estimado a precio de lista: si tienes plan Pro o Max, es lo que ese uso costaría en la API, no lo que pagas.
- **today**: la suma de todas las sesiones desde la medianoche (tu hora local), incluso las que ya cerraste.

Para sumar el día, el script guarda un archivo pequeñito por sesión en `~/.claude/cost-statusline/`, una carpeta por día, y borra las carpetas de hace más de 14 días. Si las quieres en otro lado, agrega `--state-dir /tu/carpeta` al final del comando. Agrega `--no-color` si tu terminal muestra símbolos raros.

## Es seguro porque

Solo lee los datos que le manda Claude Code, escribe esos archivitos de costo y nunca se conecta a internet. Es un solo archivo de Python sin paquetes extra, así que lo puedes leer completo.

<details>
<summary>Detalles técnicos</summary>

- **Stack:** un archivo de Python 3, solo biblioteca estándar. Probado en Python 3.9 y 3.14.
- **Entrada:** el JSON que Claude Code manda por stdin ([documentación](https://code.claude.com/docs/en/statusline)). Lee `model.display_name`, `context_window.total_input_tokens`, `context_window.context_window_size`, `context_window.remaining_percentage`, `cost.total_cost_usd` y `session_id`. No hay tabla de precios: el costo viene de Claude Code.
- **Versiones viejas de Claude Code:** si falta `context_window`, saca los tokens del último mensaje de `transcript_path` y asume una ventana de 200k (1M si el id del modelo lo dice).
- **Total del día:** `<state-dir>/AAAA-MM-DD/<session_id>.json` guarda `start` (lo que la sesión había gastado antes de hoy), `last` y `banked`. Hoy = suma de `last - start + banked`. Una sesión retomada de ayer solo cuenta lo que gastó hoy. Si el costo de una sesión baja (el contador volvió a cero), lo que ya había gastado queda en `banked`. Cada sesión escribe solo su archivo, así que dos chats a la vez no se pisan.
- **Limitaciones:** el día solo cuenta las sesiones que estuvieron abiertas con esta línea instalada. El costo de subagentes u otras herramientas solo cuenta si Claude Code lo incluye en `total_cost_usd`.
- **Pruebas:** `python3 -m unittest discover -s tests` (datos de ejemplo inventados, sin red).

</details>

## Preguntas y siguientes pasos

- Lo comparto tal cual: abre un issue y lo reviso cuando pueda.
- No es oficial. No lo hizo Anthropic ni tiene relación con Anthropic.
- Licencia MIT.

## Más herramientas así

Publico herramientas gratis como esta en mi newsletter, [Val en Nerd Heart](https://valatnerdheart.substack.com).

## Quién lo hizo

Lo hice yo, [Valeria Alfuzzi](https://www.valeriaalfuzzi.com), consultora de Notion y arquitecta de sistemas con IA en [Nerd Heart](https://nerdheart.net). Si quieres algo así para tu negocio, o tienes una idea para mejorarlo, escríbeme a [team@nerdheart.net](mailto:team@nerdheart.net) o pasa por [valeriaalfuzzi.com](https://www.valeriaalfuzzi.com).
