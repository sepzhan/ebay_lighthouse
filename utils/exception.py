class CrNumberHaveNotDateError(Exception):
    pass


class MissDeviceInfo(Exception):
    def __init__(self, err_details: str):
        self.message = f"miss device info during syncing ap and controller, detail: {err_details}"
        super().__init__(self.message)
