import fcntl
import os
import shutil

import error
import run_cmd
from scaiev import CoreSupport, CoreExtensions

class BOOMSupport(CoreSupport):
    def __init__(self, size):
        self.size = size
        self.base = "deps/scaie-v/CoresSrc/BOOM"
    def copy_blacklist(self) -> list[str]:
        # The elaborated Verilog is copied by run_extra_build_steps
        return [f"{self.base}/{d}" for d in os.listdir(self.base) if d.startswith("generated-src")] + [
            f"{self.base}/riscv-boom/.git",
            f"{self.base}/riscv-boom/docs",
            f"{self.base}/rocket-chip/.git",
            f"{self.base}/rocket-chip/docs",
            f"{self.base}/rocket-chip/dependencies/chisel",
            f"{self.base}/rocket-chip/regression",
            f"{self.base}/target",
            f"{self.base}/project/target",
            f"{self.base}/project/project",
            f"{self.base}/boom_asic",
        ]
    def has_isax_support(self) -> bool:
        return True
    def scaiev_args(self) -> list[str]:
        # SCAL FIFOs must be at least as deep as the IsaxUnit queue (8), or they deadlock
        return ["-spawn_input_fifo_depth 16", "-decoupled_parallel_max 16", "-semicoupled_fifo_depth 16"]
    def run_extra_build_steps(self, target_dir, kconf_syms) -> None:
        # The elaborated Verilog does not depend on the ISAXes: elaborate once per config into the source tree
        ports = kconf_syms["SCV_EXECUTE_PORTS"].str_value or 1
        gen_dir = f"generated-src-{self.size}-p{ports}"
        cache_sv = os.path.join(self.base, gen_dir, "ScaievBoomTop.sv")
        with open(os.path.join(self.base, f".{gen_dir}.lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not os.path.exists(cache_sv):
                print(f" - BOOM_{self.size}: elaborating {gen_dir} (takes minutes)")
                # rocket-chip elaboration needs dtc
                dtc_prefix = "" if shutil.which("dtc") else "nix shell nixpkgs#dtc --command "
                run_cmd.run(self.base, f"{dtc_prefix}sbt -batch 'runMain scaievboom.Elaborate {gen_dir} {self.size} {ports}'",
                            "Could not elaborate BOOM (ScaievBoomTop.sv)", error.SCAIEV_BASE + 5, False, 200)
        os.makedirs(os.path.join(target_dir, "generated-src"), exist_ok=True)
        shutil.copy(cache_sv, os.path.join(target_dir, "generated-src", "ScaievBoomTop.sv"))

    def get_srcs_folder_name(self) -> str:
        return "BOOM"
    def get_maketop(self) -> str:
        return "BOOM_maketop.py"
    def get_extensions(self) -> CoreExtensions:
        return CoreExtensions(['I','M','A','C','Zicsr','Zifencei'], "lp64", 64)

    # -> tb srcs, core srcs, tb top module, core top module, include dirs, defines, extra sim makefile args
    def get_core_srcs(self, scal_sources, core_dir) -> tuple[list[str], list[str], str, str, list[str], list[str], dict[str, str]]:
        core_srcs = [
            "generated-src/ScaievBoomTop.sv",
            # scaiev_boom_core instantiates the glue of every possible ISAX execute unit
            *[f"scaiev_glue_p{port}.sv" for port in range(5)],
            "scaiev_decode.sv",
            "scaiev_fetch.sv",
            "scaiev_dispatch.sv",
            "scaiev_boom_core.sv",
            "BOOM_top.sv",
        ]
        return ["BOOM_tb_wrapper.sv"], core_srcs + scal_sources, "boom_testbench", "top", [], [], {}

    def get_tb_env_vars(self, kconf_syms) -> list[str]:
        return [
            "NUM_BUSSI=2",
            "BUSSI0_TYPE=AXI4",
            "BUSSI0_SIGNAME=m_axi_mem",
            "BUSSI1_TYPE=AXI4",
            "BUSSI1_SIGNAME=m_axi_ctrl",
            "IMEM_BUSIDX=0",
            "IMEM_BASE=80000000",
            "DMEM_BUSIDX=0",
            "DMEM_BASE=80100000",
            "DMEM_SIZE=00100000",
            "CTRL_BUSIDX=1",
            "CTRL_BASE=60000000",
            # The OoO core may issue speculative reads to unmapped addresses
            "ALLOW_SPECULATIVE_READS=1",
        ]

    def get_linker_file(self) -> str:
        return self._get_linker_file("BOOM")
    def get_specific_startup_file(self) -> str:
        return self._get_specific_startup_file("BOOM")
    def get_longnail_datasheet_name(self) -> str:
        return "BOOM.yaml"

def get_supported_cores():
    return [("CORE_BOOM_SMALL", "BOOM_small", BOOMSupport("small")),
            ("CORE_BOOM_MEDIUM", "BOOM_medium", BOOMSupport("medium")),
            ("CORE_BOOM_LARGE", "BOOM_large", BOOMSupport("large")),
            ("CORE_BOOM_MEGA", "BOOM_mega", BOOMSupport("mega")),
            ("CORE_BOOM_GIGA", "BOOM_giga", BOOMSupport("giga"))]
