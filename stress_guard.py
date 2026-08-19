import ctypes
import json
import logging
import os
import subprocess
import sys
import time

import psutil


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
STOP_FILE = os.path.join(BASE_DIR, "STOP.flag")
LOG_DIR = os.path.join(BASE_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "stress_guard.log")

os.makedirs(LOG_DIR, exist_ok=True)


logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8"
)

logger = logging.getLogger("CoreGuard")


DEFAULT_CONFIG = {
    "cpu_limit_percent": 50,
    "required_stress_seconds": 30,
    "sample_interval_seconds": 1,
    "grace_below_limit_seconds": 3,
    "shutdown_countdown_seconds": 15
}


def load_config():
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as file:
            json.dump(
                DEFAULT_CONFIG,
                file,
                indent=4
            )

        logger.info("config.json criado com valores padrão.")

        return DEFAULT_CONFIG.copy()

    try:

        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            config = json.load(file)

    except (OSError, json.JSONDecodeError) as error:

        raise RuntimeError(
            f"Não foi possível ler config.json: {error}"
        )

    for key, value in DEFAULT_CONFIG.items():
        config.setdefault(key, value)

    cpu_limit = config["cpu_limit_percent"]
    stress_time = config["required_stress_seconds"]
    interval = config["sample_interval_seconds"]
    grace = config["grace_below_limit_seconds"]
    countdown = config["shutdown_countdown_seconds"]

    if not isinstance(cpu_limit, (int, float)):
        raise ValueError("cpu_limit_percent precisa ser número.")

    if not 1 <= cpu_limit <= 100:
        raise ValueError(
            "cpu_limit_percent precisa estar entre 1 e 100."
        )

    if not isinstance(stress_time, (int, float)):
        raise ValueError(
            "required_stress_seconds precisa ser número."
        )

    if stress_time <= 0:
        raise ValueError(
            "required_stress_seconds precisa ser maior que zero."
        )

    if not isinstance(interval, (int, float)):
        raise ValueError(
            "sample_interval_seconds precisa ser número."
        )

    if interval <= 0:
        raise ValueError(
            "sample_interval_seconds precisa ser maior que zero."
        )

    if not isinstance(grace, (int, float)):
        raise ValueError(
            "grace_below_limit_seconds precisa ser número."
        )

    if grace < 0:
        raise ValueError(
            "grace_below_limit_seconds não pode ser negativo."
        )

    if not isinstance(countdown, (int, float)):
        raise ValueError(
            "shutdown_countdown_seconds precisa ser número."
        )

    if countdown < 0:
        raise ValueError(
            "shutdown_countdown_seconds não pode ser negativo."
        )

    return config


class SingleInstance:
    def __init__(self, name):
        self.name = name
        self.handle = None

    def acquire(self):

        kernel32 = ctypes.windll.kernel32

        ERROR_ALREADY_EXISTS = 183

        self.handle = kernel32.CreateMutexW(
            None,
            False,
            self.name
        )

        if not self.handle:
            return False

        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:

            kernel32.CloseHandle(self.handle)
            self.handle = None

            return False

        return True

    def release(self):

        if self.handle:

            ctypes.windll.kernel32.CloseHandle(
                self.handle
            )

            self.handle = None


def stop_requested():
    return os.path.exists(STOP_FILE)


def clear_stop_file():

    try:

        if os.path.exists(STOP_FILE):
            os.remove(STOP_FILE)

    except OSError as error:

        logger.warning(
            "Não foi possível remover STOP.flag: %s",
            error
        )


def cancel_shutdown():

    try:

        result = subprocess.run(
            ["shutdown", "/a"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        return result.returncode == 0

    except Exception as error:

        logger.error(
            "Erro ao cancelar shutdown: %s",
            error
        )

        return False


def shutdown_windows():

    try:

        result = subprocess.run(
            ["shutdown", "/s", "/t", "0"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        if result.returncode != 0:

            logger.error(
                "shutdown falhou: %s",
                result.stderr.strip()
            )

            return False

        return True

    except Exception as error:

        logger.exception(
            "Erro executando shutdown: %s",
            error
        )

        return False


def shutdown_countdown(seconds):

    print()
    print("=" * 60)
    print("          ESTRESSE SUSTENTADO DETECTADO")
    print("=" * 60)
    print()
    print("O computador será desligado.")
    print("Para cancelar: execute stop.bat ou pressione Ctrl+C.")
    print()

    deadline = time.monotonic() + seconds

    while True:

        if stop_requested():

            clear_stop_file()

            print()
            print("Desligamento CANCELADO.")

            logger.info(
                "Shutdown cancelado por STOP.flag."
            )

            return False

        remaining = deadline - time.monotonic()

        if remaining <= 0:
            break

        print(
            f"\rDesligando em {remaining:5.1f} segundos...",
            end="",
            flush=True
        )

        time.sleep(min(0.25, remaining))

    print()

    return True


def show_status(cpu, stress_time, below_time, limit):

    if stress_time > 0:

        status = (
            f"ESTRESSE {stress_time:5.1f}s"
        )

    else:

        status = "NORMAL         "

    if below_time > 0:

        tolerance = (
            f"TOLERÂNCIA {below_time:4.1f}s"
        )

    else:

        tolerance = "TOLERÂNCIA  0.0s"

    print(
        f"\rCPU {cpu:6.1f}% / {limit:3.0f}%"
        f" | {status}"
        f" | {tolerance}",
        end="",
        flush=True
    )


def main():
    if sys.platform != "win32":

        print(
            "ERRO: o CoreGuard V2 funciona somente "
            "no Windows."
        )

        return 1

    try:

        config = load_config()

    except Exception as error:

        print()
        print("ERRO NA CONFIGURAÇÃO:")
        print(error)

        return 1

    cpu_limit = float(
        config["cpu_limit_percent"]
    )

    required_stress = float(
        config["required_stress_seconds"]
    )

    interval = float(
        config["sample_interval_seconds"]
    )

    grace = float(
        config["grace_below_limit_seconds"]
    )

    countdown = float(
        config["shutdown_countdown_seconds"]
    )

    instance = SingleInstance(
        "CoreGuardV2_Heitor"
    )

    if not instance.acquire():

        print()
        print(
            "ERRO: o CoreGuard já está executando."
        )

        return 1

    clear_stop_file()

    logger.info("========================================")
    logger.info("CoreGuard V2 iniciado.")
    logger.info(
        "CPU=%s%% | Stress=%ss | Interval=%ss | Grace=%ss",
        cpu_limit,
        required_stress,
        interval,
        grace
    )

    print()
    print("=" * 60)
    print("                    COREGUARD V2")
    print("=" * 60)
    print()
    print(f"Limite da CPU       : {cpu_limit:.0f}%")
    print(
        f"Estresse necessário : "
        f"{required_stress:.0f} segundos"
    )
    print(f"Intervalo           : {interval:.1f} segundos")
    print(f"Tolerância          : {grace:.1f} segundos")
    print(f"Countdown            : {countdown:.0f} segundos")
    print()
    print("Cancelar: stop.bat ou Ctrl+C")
    print("=" * 60)
    print()

    stress_started = None
    below_started = None

    try:

        psutil.cpu_percent(interval=None)

        while True:

            if stop_requested():

                clear_stop_file()

                print()
                print("\nMonitoramento encerrado.")

                logger.info(
                    "Monitoramento encerrado por STOP.flag."
                )

                break

            try:

                cpu = psutil.cpu_percent(
                    interval=interval
                )

            except Exception as error:

                print()
                print(
                    "\nERRO ao medir CPU:",
                    error
                )

                logger.error(
                    "Falha ao medir CPU: %s",
                    error
                )

                stress_started = None
                below_started = None

                time.sleep(2)

                continue

            now = time.monotonic()

            if cpu >= cpu_limit:

                below_started = None

                if stress_started is None:

                    stress_started = now

                    logger.info(
                        "Estresse iniciado. CPU=%.1f%%",
                        cpu
                    )

                stress_time = (
                    now - stress_started
                )

                below_time = 0

            else:

                below_time = 0

                if stress_started is not None:

                    if below_started is None:

                        below_started = now

                    below_time = (
                        now - below_started
                    )

                    if below_time >= grace:

                        logger.info(
                            "Estresse cancelado. "
                            "CPU ficou abaixo do limite por %.1fs.",
                            below_time
                        )

                        stress_started = None
                        below_started = None

                        stress_time = 0

                    else:

                        stress_time = (
                            now - stress_started
                        )

                else:

                    stress_time = 0

            show_status(
                cpu,
                stress_time,
                below_time,
                cpu_limit
            )

            if (
                stress_started is not None
                and stress_time >= required_stress
            ):

                print()
                print()

                logger.warning(
                    "Estresse confirmado: "
                    "CPU %.1f%% por %.1fs.",
                    cpu,
                    stress_time
                )

                if not shutdown_countdown(
                    countdown
                ):

                    stress_started = None
                    below_started = None

                    continue

                if stop_requested():

                    clear_stop_file()

                    print(
                        "\nDesligamento CANCELADO."
                    )

                    logger.info(
                        "Shutdown cancelado antes da execução."
                    )

                    continue

                print()
                print(
                    "Executando desligamento do Windows..."
                )

                logger.warning(
                    "Executando shutdown."
                )

                success = shutdown_windows()

                if success:

                    logger.warning(
                        "Comando shutdown enviado com sucesso."
                    )

                    break

                else:

                    print(
                        "ERRO: o Windows não aceitou "
                        "o comando de desligamento."
                    )

                    logger.error(
                        "Falha no shutdown."
                    )

                    stress_started = None
                    below_started = None

    except KeyboardInterrupt:

        print()
        print()
        print("Monitoramento interrompido.")

        logger.info(
            "Monitoramento interrompido por Ctrl+C."
        )

        cancel_shutdown()

    finally:

        clear_stop_file()
        instance.release()

        logger.info(
            "CoreGuard V2 encerrado."
        )

        logger.info("========================================")

    return 0


if __name__ == "__main__":
    sys.exit(main())