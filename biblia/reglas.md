# Biblia de Noctexto

**Noctexto** (@noctexto) · "Los mensajes que llegan de madrugada." Mascota: un búho que lee chats ajenos.
Comunidad: los noctámbulos. Tono: misterio adictivo, nunca morboso. Marca para todo el mundo hispano.

Reglas para quien escribe los guiones (la tarea semanal de Claude). Todo guion entra a `guiones/cola/`
y tiene que pasar `python herramientas/validar.py` antes de hacer commit.

## Qué hacemos
Historias contadas como conversación de chat, en **español neutro latinoamericano**, para reels de Facebook y TikTok de 50 a 70 s
(en TikTok, más de un minuto cuenta para su programa de pagos).
Dos géneros, alternados en la cola: **drama** (pareja, familia, amistades, herencias, secretos)
y **suspenso** (números desconocidos, casas, mensajes imposibles, alguien que sabe demasiado).
Público: adultos de 18 a 55 años en todo el mundo hispano (México, Centroamérica, Caribe, Sudamérica, Estados Unidos
y España) que ven Facebook o TikTok en el celular. Una historia de Noctexto tiene que entenderse igual en
Guadalajara, Bogotá, Lima, Buenos Aires, Miami o Madrid.

## Estructura de una serie
- Cada serie tiene de **2 a 4 partes**. Elige el largo según cuánta historia hay de verdad: 2 para un giro limpio,
  3 o 4 solo cuando cada parte trae una revelación nueva (no estires). Mezcla largos en la cola.
- Cada parte intermedia termina en un giro; la última cierra la historia y abre el dilema para votar.
- **Dos carriles.** La cola alterna carril A (drama) y carril B (suspenso): posiciones impares = A, pares = B.
  Cada carril publica una serie completa y luego la siguiente. Como salen 2 al día, cada parte sale 24 h
  después de la anterior de su serie, a la misma hora (eso promete el post).
  Para saber en qué carril va el siguiente archivo, mira el último número de la cola: si es impar, el siguiente es B.
- Nunca dejes una serie sin final en la cola: si escribes la parte 1, escribe también las demás.
- El celular se ve igual en todas las partes de una serie (lo fija el sistema por el nombre de la serie):
  conserva el mismo contacto, nombre, emoji y estilo de escritura entre partes.

## El guion (formato JSON)
```json
{
  "id": "d014-boda-p1",                 // d=drama, s=suspenso, número de serie, slug, parte
  "serie": "La boda de mi mejor amiga",
  "parte": 1,
  "de_partes": 3,                       // total de partes de la serie (2 a 4)
  "genero": "drama",
  "gancho": "Mi mejor amiga me escribió una hora antes de su boda 😳",   // máx 70 caracteres
  "gancho_voz": "Mi mejor amiga me escribió una hora antes de su boda.", // sin emojis, como se dice
  "hora": "17:42",                      // hora del celular, coherente con la historia
  "contacto": {"nombre": "Sofi 💍", "voz": "f", "estado": "en línea"},
  "yo": {"voz": "f"},
  "mensajes": [
    {"de": "ellos", "texto": "..."},
    {"de": "yo", "texto": "..."},
    {"de": "ellos", "texto": "...", "eliminar": true},  // aparece y luego "Se eliminó este mensaje"
    {"de": "sistema", "texto": "Sofi envió una foto"}   // aviso gris centrado (no se lee en voz)
  ],
  "final": {"pregunta": "¿Por qué no llegó a la iglesia?",          // parte intermedia
            "siguiente": "Mañana: lo que decía el mensaje"},
  // en la última parte: {"pregunta": "¿Hizo bien Sofi?", "accion": "comentar", "opciones": ["Sí, muy bien", "No, se equivocó"]}
  "descripcion": "Texto del post: 1–2 frases que repiten la intriga. El sistema arma el post así: gancho (primera línea, lo único que se ve sin 'ver más'), esta descripción, la pregunta del final invitando a comentar (o la votación 1/2) y la línea de 'Parte X de Y'. No repitas el gancho palabra por palabra aquí.",
  "hashtags": ["#historias", "#drama", "#chat"],
  "visual": {"tema": "rosa", "fondo": "carrera", "paleta": "atardecer"}   // opcional
}
```
- Nombre de archivo: `NNNN_<id>.json`, con NNNN consecutivo a partir del número más alto que exista en
  `guiones/cola` y `guiones/publicados`. El orden de la cola es el orden alfabético.
- 16 a 22 mensajes (máximo 26), la mayoría cortos. Cada mensaje cabe en 1 o 2 líneas de celular (idealmente menos de 60 caracteres; máximo 140).
- `voz`: "m" o "f". El contacto y "yo" pueden ser del mismo género; el sistema usa voces distintas.
- `visual` es opcional. Temas: noche, claro, rosa, verde. Fondos: carrera, salto. Paletas: atardecer, neon, dia, nieve.
  Si lo omites se elige solo, distinto en cada video.

## Cómo escribir para que retenga
1. **El primer mensaje ya trae conflicto.** Nada de "hola, ¿cómo estás?". Ejemplo: "No abras la puerta del sótano".
2. **El gancho de arriba promete algo concreto** (quién, cuándo, qué) y se entiende sin audio.
3. **Un giro cada 4–5 mensajes**: un dato nuevo, una contradicción, un mensaje eliminado, una foto.
4. **Escribe como se chatea de verdad, en español que se entienda en todo el mundo hispano.** Es lo que hace que suene fluido y natural:
   - **Ráfagas:** una idea se manda en 2 o 3 mensajes cortos seguidos ("Oye" / "¿ya te dijo el abogado?").
     El sistema los junta visualmente y los encadena rápido, así que úsalas: en promedio la mitad de los
     mensajes debe ir en ráfaga. Muchos mensajes de 2 a 8 palabras; pocos de más de 15.
   - **Reacciones cortas** que dan ritmo: "¿Qué?", "Espera", "Nadie", "Ups", "Era ella", "En serio", "Ay no".
   - **Coloquial pero neutro:** "oye", "en serio", "obvio", "por favor", "ya", "ay no", "qué raro", "ni modo",
     "jajaja". Prohibidos los regionalismos que no viajan: neta, carnal, chela, güey, depa, refri, ahorita, chamba,
     che, boludo, pibe, guay, mola, tío (como "amigo"), parce, chimba… El validador rechaza los más comunes.
   - **Nada local:** sin ciudades reales (di "otra ciudad", "la costa", "la capital"), sin monedas ni cantidades
     con moneda ("85 mil", no "85 mil pesos"), sin ladas ni números completos, sin trámites de un solo país.
     Nombres que existen en todos lados: Daniel, Sofía, Andrés, Valeria, Lucía, Mario, Elena, Leo, Marta.
   - **Nada de exposición:** nadie le explica al otro algo que ya sabe ("como sabes, tu abuela murió el martes").
     Los datos salen en la discusión, en una foto, en un mensaje borrado.
   - Mayúsculas solo para gritar, puntos suspensivos para la duda, emojis con medida. Sin faltas de ortografía
     ni abreviaturas raras: la voz lee todo.
5. **"eliminar": true** como máximo una vez por video y en un momento clave.
6. **El cierre (lo más importante después del gancho).** El video termina en el punto más alto; nada de despedidas.
   - **El último mensaje es el pico**: la revelación, la confrontación o la amenaza. Nunca un mensaje de relleno después.
   - **Partes intermedias:** corta con la pregunta abierta. El sistema deja al contacto "escribiendo…" (la respuesta
     queda para mañana) y pone la tarjeta con `pregunta` + `siguiente`. `siguiente` anuncia algo concreto que se verá
     ("Mañana: lo que decía la carta"), nunca "continuará".
   - **Última parte:** resuelve la historia y cierra con un dilema de dos bandos. `accion: "comentar"` y dos `opciones`
     cortas y opuestas (máx 16 caracteres); el público vota 1 o 2 en comentarios, que es lo que más empuja el alcance.
   - `pregunta`: concreta de ESTA historia, máx 36 caracteres. Prohibido "¿Qué harías tú?" y "No vas a creer lo que pasó".
   - Una sola acción por video: seguir (intermedias) o comentar (finales). El sistema la narra en voz y la agrega al post.
7. Detalles concretos que den verdad y que existan en todo el mundo hispano: la tía, la abuela, el abogado,
   la herencia, la boda, la terminal de autobuses, el turno de noche, la casa rentada, la foto del grupo
   familiar. Sin estereotipos que se burlen de un grupo.

## Dos formatos: chat y siluetas (prueba desde el 29/10/2026)
- Cada serie completa sale en UN formato. Se alternan por serie dentro de cada carril: si la última serie del carril fue chat,
  la siguiente es siluetas, y viceversa. Así se compara cómo lo recibe el público.
- **chat** (por defecto): el celular de siempre.
- **siluetas**: `"formato": "siluetas"` en todas las partes de la serie. El mismo guion se cuenta con escenas dibujadas: cada personaje
  es una silueta a contraluz en su lugar, con subtítulo cuando habla; el celular aparece al inicio, en fotos, en el mensaje borrado y en
  el final. Elige los lugares con `"siluetas": {"yo": "cuarto", "contacto": "calle"}` (cuarto, sala, cocina, calle, oficina, porche;
  porche = alguien de pie frente a una puerta, de espaldas). Mismos lugares en todas las partes. La figura sale de la voz: mujer, hombre,
  madura (chongo) o mayor (boina).
- Al analizar métricas, compara chat contra siluetas (el formato está en cada guion de `guiones/publicados/`).

## Voces (naturales, con emoción)
- El motor usa voces naturales (config.json → "voces": "natural"; ver `voces_naturales/LEEME.md`). Banco: mujeres `sofia` (joven adulta),
  `joven_f` (veintitantos), `madura` (mamá, suegra, jefa); hombres `andres` (joven adulto), `joven_m` (veintitantos), `grave` (mayor:
  papá, abogado, guardia, vagabundo). Aprobadas por Adrian el 29/10/2026; sofia y andres son las favoritas, úsalas en los protagonistas.
  Varía el timbre del otro personaje entre series para que no suenen todas igual. Elige el timbre con `"timbre"` en `contacto` o `yo` (por ejemplo `{"nombre": "Mamá", "voz": "f", "timbre": "madura"}`);
  si no lo pones, la protagonista es sofia/andres y el otro personaje toma otra voz. La voz se mantiene en todas las partes de la serie.
- Cada línea se actúa con una emoción: grito, miedo, triste, duda, alegre o normal. El motor la deduce del texto (¡!, MAYÚSCULAS, "perdón",
  "no hagas ruido", "?", "…"); para forzarla pon `"emocion": "miedo"` en el mensaje. Úsalo en los mensajes clave (el borrado, el cliffhanger).
- Las voces naturales hablan más lento que las anteriores: el video real dura ~1.14 × lo que estima el validador. Apunta a 50–58 s estimados
  para caer en 57–66 s reales.

## Avance (lo pone el motor)
- Cada video abre con un **avance**: el mensaje más fuerte de la historia en grande, con su voz, y luego "Minutos antes…" y el chat desde el principio. En partes intermedias es el último mensaje (el cliffhanger); en la última parte, el mensaje borrado o uno de en medio, para no regalar el final.
- Si otro mensaje funciona mejor como avance, pon `"avance": N` (número de mensaje, desde 1) en el guion; `"avance": false` lo quita. El mensaje del avance debe entenderse solo y medir menos de 90 caracteres.
- Las partes 2+ muestran "Parte N · la parte 1 está en el perfil" los primeros segundos y lo repiten en el texto del post.

## Lo que nunca va (políticas de Meta y anunciantes)
- Personas reales, famosos, políticos, marcas o nombres de apps reales (el validador revisa algunas).
- Menores en cualquier situación romántica o sexual; contenido sexual explícito.
- Violencia gráfica, armas descritas, suicidio o autolesión, drogas.
- Discurso de odio, burlas por origen, religión, cuerpo o discapacidad.
- Desinformación presentada como real (nada de "esto le pasó a una mujer en Durango ayer"). Son historias de ficción.
- Cebos engañosos: el gancho tiene que cumplirse en el video.

## Originalidad (para no perder la monetización)
- Cada serie es una premisa nueva. Revisa los títulos en `guiones/publicados/` y `guiones/cola/` antes de escribir.
- No reescribas historias de Reddit, películas o de otros creadores. Inventa.
- Varía: quién escribe primero, la hora, el tipo de giro, el estado del contacto, el número de partes.

## Aprender de las métricas
`registro/metricas.csv` trae las métricas de cada reel publicado (reproducciones, alcance, tiempo de visualización,
interacciones). Cada semana:
- Compara drama contra suspenso y parte 1 contra partes siguientes.
- Repite el tipo de premisa y de gancho de los 3 mejores; deja de usar el de los 3 peores.
- Anota en `biblia/aprendizajes.md` qué cambiaste y por qué (una línea por semana).

## Facebook orgánico
- Cada turno publica el reel y, aparte, la portada como foto en el muro de la página con el gancho, la intriga, el enlace al reel y la pregunta. Así la página tiene actividad diaria sin anuncios ni invitaciones.
- `registro/comentarios_facebook.csv` lista los comentarios de los reels; `respuestas = 0` es un comentario que nadie ha contestado. Adrian los contesta a mano (nada de respuestas automáticas). En el resumen semanal di cuántos hay sin respuesta.

## Marca en cada video (lo pone el sistema, no el guion)
- Sonido de marca (tres notas) al arrancar, título con la tipografía de marca, ojos del búho en la isla del celular,
  @noctexto debajo del celular, tarjeta de cierre en ámbar con "Sigue a @noctexto" y #noctexto en el post.
- Nunca menciones a Noctexto dentro del chat: la marca es quien encontró el chat, no un personaje.
