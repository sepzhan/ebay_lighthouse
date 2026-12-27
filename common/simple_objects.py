from collections import namedtuple

ModuleRow = namedtuple('ModuleRow',
                       ['device__name', 'name', 'model__pid',
                        'serial_number'])
DeviceRow = namedtuple('DeviceRow',
                       ['name', 'mgmt_ip', 'dev_class', 'vendor', 'model',
                        'image_version', 'serial_number'])
