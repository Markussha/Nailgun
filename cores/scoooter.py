import os
import shutil

import error
import run_cmd
from scaiev import CoreSupport, CoreExtensions

class ScoooterSupport(CoreSupport):
    def __init__(self, datasheet: str, test_config: str, ifuinst: int, has_rob_id: bool):
        self.datasheet = datasheet
        self.test_config = test_config
        self.ifuinst = ifuinst
        # bsc elides the zero-width ROB-ID pins of a single-entry ROB
        self.has_rob_id = has_rob_id
    def copy_blacklist(self) -> list[str]:
        return [
            "deps/scaie-v/CoresSrc/scoooter/docs",
            "deps/scaie-v/CoresSrc/scoooter/tools",
        ]
    def has_isax_support(self) -> bool:
        return True
    def scaiev_args(self) -> list[str]:
        return [
            # Late retire handling gates the spawn result on the core retiring the ISAX
            # first, but scoooter retires via the result injection itself -> deadlock
            "-decoupled_without_retire_handling",
            # Without the retire gate, the input FIFO trips Verilator's "Multiple Write
            # refs on LHS of NBA" assertion; scoooter completes one spawn at a time
            "-decoupled_without_input_fifo",
        ]
    def run_extra_build_steps(self, target_dir, kconf_syms) -> None:
        core_dir = os.path.join(target_dir, "core")
        test_config = os.path.join(target_dir, "testConfigs", self.test_config)
        if not os.path.exists(test_config):
            error.exit_error(f"scoooter testConfig not found: {test_config}", error.SCAIEV_BASE + 4)
        shutil.copy(test_config, os.path.join(core_dir, "src", "Config.bsv"))

        # BSVTools is a submodule of the scoooter sources
        run_cmd.run(core_dir, "../BSVTools/bsvAdd.py --path .", "Could not register BSVTools", error.SCAIEV_BASE + 4, False)
        run_cmd.run(core_dir, "make SIM_TYPE=VERILOG SOC=1 compile_top", "Could not build scoooter Verilog",
                    error.SCAIEV_BASE + 5, False, 600)
        for v in ("mkDaveAXIWrapper.v", "mkDave.v"):
            shutil.copy(os.path.join(core_dir, "build", "verilog", v), target_dir)

    def get_srcs_folder_name(self) -> str:
        return "scoooter"
    def get_maketop(self) -> str:
        return "scoooter_maketop.py"
    def get_extensions(self) -> CoreExtensions:
        return CoreExtensions(['I', 'M', 'Zicsr'], "ilp32", 32)

    # -> tb srcs, core srcs, tb top module, core top module, include dirs, defines, extra sim makefile args
    def get_core_srcs(self, scal_sources, core_dir) -> tuple[list[str], list[str], str, str, list[str], list[str], dict[str, str]]:
        return (
            ["scoooter_tb_wrapper.sv", "scoooter_scaiev_adapter.sv"],
            ["mkDaveAXIWrapper.v", "mkDave.v", "scoooter_top.sv"] + scal_sources,
            "scoooter_wrapper",
            "top",
            [],
            ["SCAIEV_HAS_ROB_ID"] if self.has_rob_id else [],
            # IFUINST sets the fetch-bus width (IFUINST*32 bits) of the top template's fetch adapter
            {"default": f"EXTRA_ARGS += -DIFUINST={self.ifuinst}\nEXTRA_ARGS += -y $(shell dirname $(shell which bsc))/../lib/Verilog"},
        )

    def get_tb_env_vars(self, kconf_syms) -> list[str]:
        return [
            "NUM_BUSSI=2",
            "BUSSI0_TYPE=AXI4",
            "BUSSI0_SIGNAME=m_axi_instr",
            "BUSSI1_TYPE=AXI4",
            "BUSSI1_SIGNAME=m_axi_data",
            "IMEM_BUSIDX=0",
            "IMEM_BASE=00000000",
            "DMEM_BUSIDX=1",
            "DMEM_BASE=00010000",
            "DMEM_SIZE=00010000",
            # Write-only region past DMEM; the data AXI master forwards writes there
            "CTRL_BUSIDX=1",
            "CTRL_BASE=00020000",
        ]

    def get_linker_file(self) -> str:
        return self._get_linker_file("scoooter")
    def get_specific_startup_file(self) -> str:
        return self._get_specific_startup_file("scoooter")
    def get_longnail_datasheet_name(self) -> str:
        return self.datasheet

def get_supported_cores():
    return [
        ("CORE_SCOOOTER_SIMPLE", "scoooter_simple", ScoooterSupport("scoooter_simple.yaml", "simple_nopred_scaiev.bsv", ifuinst=1, has_rob_id=False)),
        ("CORE_SCOOOTER_MEDIUM", "scoooter_medium", ScoooterSupport("scoooter_medium.yaml", "medium_nopred_scaiev.bsv", ifuinst=2, has_rob_id=True)),
        ("CORE_SCOOOTER_HIGH", "scoooter_high", ScoooterSupport("scoooter_high.yaml", "high_nopred_scaiev.bsv", ifuinst=4, has_rob_id=True)),
    ]
