window.LAMPION_MODEL = {
 "source": "maps/eger_netedit_realistic",
 "nodes": {
  "J1": {
   "x": 1.4,
   "y": -65.08,
   "name": "Négysáv"
  },
  "J10": {
   "x": 140.05,
   "y": 392.44,
   "name": "Dr. Nagy Sándor utca"
  },
  "J11": {
   "x": 136.94,
   "y": 540.68,
   "name": "Rózsa Károly utca"
  },
  "J12": {
   "x": -90.8,
   "y": 537.2,
   "name": "Kossuth Zsuzsa utca"
  },
  "J13": {
   "x": -12.9,
   "y": 763.88,
   "name": "Felsőváros"
  },
  "J2": {
   "x": -3.31,
   "y": 32.56,
   "name": null
  },
  "J3": {
   "x": -5.3,
   "y": 78.31,
   "name": null
  },
  "J4": {
   "x": 65.34,
   "y": 86.73,
   "name": "Belváros"
  },
  "J5": {
   "x": -9.17,
   "y": 127.63,
   "name": null
  },
  "J6": {
   "x": -69.34,
   "y": 126.78,
   "name": "Petőfi tér"
  },
  "J7": {
   "x": -13.18,
   "y": 299.82,
   "name": null
  },
  "J8": {
   "x": -14.57,
   "y": 386.97,
   "name": null
  },
  "J9": {
   "x": -13.41,
   "y": 536.16,
   "name": null
  }
 },
 "edges": [
  {
   "ids": [
    "-E0",
    "E0"
   ],
   "from": "J2",
   "to": "J1",
   "q": 2090,
   "lanes": 3
  },
  {
   "ids": [
    "-E1",
    "E1"
   ],
   "from": "J3",
   "to": "J2",
   "q": 2090,
   "lanes": 3
  },
  {
   "ids": [
    "-E10",
    "E10"
   ],
   "from": "J12",
   "to": "J9",
   "q": 420,
   "lanes": 3
  },
  {
   "ids": [
    "-E11",
    "E11"
   ],
   "from": "J13",
   "to": "J9",
   "q": 1690,
   "lanes": 3
  },
  {
   "ids": [
    "-E2",
    "E2"
   ],
   "from": "J4",
   "to": "J3",
   "q": 760,
   "lanes": 4
  },
  {
   "ids": [
    "-E3",
    "E3"
   ],
   "from": "J5",
   "to": "J3",
   "q": 1850,
   "lanes": 4
  },
  {
   "ids": [
    "-E4"
   ],
   "from": "J6",
   "to": "J5",
   "q": 150,
   "lanes": 3
  },
  {
   "ids": [
    "-E5",
    "E5"
   ],
   "from": "J7",
   "to": "J5",
   "q": 1780,
   "lanes": 4
  },
  {
   "ids": [
    "-E6",
    "E6"
   ],
   "from": "J8",
   "to": "J7",
   "q": 1780,
   "lanes": 3
  },
  {
   "ids": [
    "-E7",
    "E7"
   ],
   "from": "J9",
   "to": "J8",
   "q": 1710,
   "lanes": 3
  },
  {
   "ids": [
    "E8"
   ],
   "from": "J8",
   "to": "J10",
   "q": 70,
   "lanes": 1
  },
  {
   "ids": [
    "E9"
   ],
   "from": "J9",
   "to": "J11",
   "q": 400,
   "lanes": 3
  }
 ],
 "junctions": [
  {
   "id": "J3",
   "name": "Négysáv / Belváros",
   "x": -5.3,
   "y": 78.31,
   "controlled": true,
   "arms": [
    {
     "edge": "-E2",
     "from": "Belváros",
     "lanes": 4,
     "q": 500,
     "stage": 2
    },
    {
     "edge": "-E3",
     "from": "Petőfi tér",
     "lanes": 4,
     "q": 760,
     "stage": 0
    },
    {
     "edge": "E1",
     "from": "Négysáv",
     "lanes": 4,
     "q": 1090,
     "stage": 0
    }
   ],
   "stages": [
    {
     "green": 37,
     "intergreen": 3,
     "peds": true,
     "parts": [
      25,
      12
     ]
    },
    {
     "green": 22,
     "intergreen": 3,
     "peds": true,
     "parts": [
      22
     ]
    },
    {
     "green": 18,
     "intergreen": 3,
     "peds": true,
     "parts": [
      18
     ]
    }
   ]
  },
  {
   "id": "J5",
   "name": "Petőfi tér",
   "x": -9.17,
   "y": 127.63,
   "controlled": true,
   "arms": [
    {
     "edge": "-E4",
     "from": "Petőfi tér",
     "lanes": 3,
     "q": 150,
     "stage": 1
    },
    {
     "edge": "-E5",
     "from": "Dr. Nagy Sándor utca",
     "lanes": 4,
     "q": 650,
     "stage": 0
    },
    {
     "edge": "E3",
     "from": "Négysáv / Belváros",
     "lanes": 3,
     "q": 1090,
     "stage": 0
    }
   ],
   "stages": [
    {
     "green": 37,
     "intergreen": 3,
     "peds": true,
     "parts": [
      37
     ]
    },
    {
     "green": 23,
     "intergreen": 3,
     "peds": true,
     "parts": [
      18,
      5
     ]
    },
    {
     "green": 20,
     "intergreen": 3,
     "peds": false,
     "parts": [
      20
     ]
    }
   ]
  },
  {
   "id": "J8",
   "name": "Dr. Nagy Sándor utca",
   "x": -14.57,
   "y": 386.97,
   "controlled": false,
   "arms": [
    {
     "edge": "-E7",
     "from": "Kossuth Zsuzsa utca / Rózsa Károly utca",
     "lanes": 3,
     "q": 650,
     "stage": null
    },
    {
     "edge": "E6",
     "from": "Petőfi tér",
     "lanes": 4,
     "q": 1130,
     "stage": null
    }
   ],
   "stages": []
  },
  {
   "id": "J9",
   "name": "Kossuth Zsuzsa utca / Rózsa Károly utca",
   "x": -13.41,
   "y": 536.16,
   "controlled": true,
   "arms": [
    {
     "edge": "-E10",
     "from": "Kossuth Zsuzsa utca",
     "lanes": 3,
     "q": 300,
     "stage": 2
    },
    {
     "edge": "-E11",
     "from": "Felsőváros",
     "lanes": 3,
     "q": 750,
     "stage": 1
    },
    {
     "edge": "E7",
     "from": "Dr. Nagy Sándor utca",
     "lanes": 3,
     "q": 1060,
     "stage": 0
    }
   ],
   "stages": [
    {
     "green": 36,
     "intergreen": 3,
     "peds": true,
     "parts": [
      12,
      24
     ]
    },
    {
     "green": 29,
     "intergreen": 3,
     "peds": true,
     "parts": [
      12,
      17
     ]
    },
    {
     "green": 13,
     "intergreen": 3,
     "peds": true,
     "parts": [
      13
     ]
    }
   ]
  }
 ]
};
