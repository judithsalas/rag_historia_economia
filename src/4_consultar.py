"""Paso 4: pregunta al sistema desde la terminal.

Uso:
    python src/4_consultar.py "¿Por qué se produjo la Gran Depresión?"       (redacta consulta.MODELO)
    python src/4_consultar.py "¿Cuál fue la inflación de España en 2022?" --depurar
    python src/4_consultar.py --modelo gemma4:12b "Compara 1929 y 2008"      (otro: uno local de Ollama, o uno «claude-», de pago)
    python src/4_consultar.py                      (sin pregunta: las va pidiendo; línea vacía para salir)

--depurar enseña cómo se ha llegado a la respuesta: camino elegido, lo que las reglas han
entendido, los padres recuperados con su similitud y lo que la comprobación de citas ha quitado.

Cada respuesta queda apuntada en el registro de consultas (ver registro.py).
"""

import argparse
import sys

import ollama

import clio
import consulta
import registro


def ensenar(resultado, depurar):
    print("\n" + resultado["respuesta"])
    if resultado["abstencion"] and resultado["motivo"]:
        print(f"\nMotivo: {resultado['motivo']}")
    if not depurar:
        return
    lectura = resultado["lectura"]
    print(f"\n--- cómo se ha respondido ({resultado['segundos']} s) ---")
    print(f"pregunta: {lectura['pide']} | camino: {lectura['tipo']} | modelo: {resultado['modelo'] or 'ninguno'}")
    print(f"ámbitos: {lectura['ambitos'] or '-'} | años: {lectura['anios'] or '-'} | rango: {lectura['rango'] or '-'} "
          f"| mes: {lectura['mes'] or '-'} | nombres que no conozco: {lectura['desconocidos'] or '-'}")
    print(f"periodo con nombre: {lectura['periodo'][:3] if lectura['periodo'] else '-'} "
          f"| nombres aproximados: {lectura['aproximados'] or '-'}")
    print(f"serie más parecida: {lectura['indicador']} (parecido {lectura['parecido']:.2f}; "
          f"mínimo para ir a por cifras {consulta.UMBRAL_SERIE}) | series nombradas tal cual: {lectura['nombradas'] or '-'}")
    for evidencia in resultado["evidencias"]:
        padre = evidencia["padre"]
        pasa = "por palabras" if evidencia["por_palabras"] else "pasa" if evidencia["valida"] else "no llega al umbral"
        print(f"  [{evidencia['n']}] similitud {evidencia['similitud']:.3f} ({pasa}) · {padre['titulo']} · "
              f"{padre['seccion'] or 'sin sección'} · {padre['id_padre']}")
    for aviso in resultado["avisos"]:
        print(f"aviso: {aviso}")
    if resultado["llamada"]:
        llamada = resultado["llamada"]
        dolares = registro.coste(llamada)
        print(f"llamada al modelo: {llamada['segundos']} s · {llamada.get('tokens_prompt')} tokens de entrada y "
              f"{llamada.get('tokens_salida')} de salida" + ("" if dolares is None else f" · {dolares:.3f} $"))


def main():
    lector = argparse.ArgumentParser(description="Pregunta al RAG de historia económica.")
    lector.add_argument("pregunta", nargs="?")
    lector.add_argument("--modelo", default=consulta.MODELO, help=f"modelo que redacta (por defecto, {consulta.MODELO})")
    lector.add_argument("--depurar", action="store_true", help="enseña el camino, las evidencias y los avisos")
    argumentos = lector.parse_args()

    preguntas = [argumentos.pregunta] if argumentos.pregunta else iter(lambda: input("\nPregunta: ").strip(), "")
    try:
        for pregunta in preguntas:
            resultado = consulta.responder(pregunta, argumentos.modelo)
            registro.apuntar(pregunta, resultado)
            ensenar(resultado, argumentos.depurar)
    except (EOFError, KeyboardInterrupt):
        print()
    except (ollama.ResponseError, ConnectionError) as error:
        sys.exit(f"Ollama no ha respondido ({error}). ¿Está abierto y tiene el modelo {argumentos.modelo}? Mira «ollama list».")
    except (clio.FalloDelServicio, clio.RespuestaInvalida) as error:
        sys.exit(f"No se ha podido redactar la respuesta: {error}.")


if __name__ == "__main__":
    main()
