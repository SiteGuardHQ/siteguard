"""Install only into root-owned reviewed collector directory."""
import sys
sys.path.insert(0,"/opt/siteguard-domain")
from domain_collector import main
main()
